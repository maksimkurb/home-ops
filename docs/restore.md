# Restore PostgreSQL

Two backups of `homelab-pgsql` go to MinIO every night, encrypted before upload with one key:

| Backup | Bucket | Good for | Reaches back |
| --- | --- | --- | --- |
| WAL-G base backup and WAL | `postgres-wal` | the whole cluster at any second | about a week |
| `pg_dumpall` (`encrypted-dump-homelab-pgsql`) | `postgres-logical` | one database, older data, another Postgres version | 3 months, state at 00:30 |

## The Key

Bitwarden entry `k8s/database/zalando/BACKUP_ENCRYPTION_KEY` (32 bytes, hex). External Secrets puts it into the pods, so a restore
inside the cluster needs no manual step. Keep a second copy outside the server and outside Bitwarden: **without the key the backups are lost**.

Backups made before encryption was switched on do not open while the key is set. To restore one, remove `CLONE_WALG_LIBSODIUM_KEY`
from `external-secret.yaml` first. A base backup and its WAL must be from the same side of the switch.

## Recover Some Data: Clone Next to the Live Cluster

The live cluster is not touched. Prefer this over a rollback.

1. Get the UID of the source cluster:

   ```sh
   kubectl -n database get postgresql homelab-pgsql -o jsonpath='{.metadata.uid}'
   ```

2. On the node `k3s-server`, create a folder for the clone on the Postgres disk. It needs as much free space as the live data takes:

   ```sh
   install -d -o 101 -g 103 /postgres/homelab-restore
   ```

   Do not use `local-path`: WAL-G syncs every file, which takes 140 ms each on `tank`. MinIO then drops the connection
   (`Extraction error ... unexpected EOF`) and the restore never ends.

3. Create the volume and the clone. The time needs a time zone and must be later than the end of the oldest base backup.
   If a try fails, start again with another name: leftovers of the old one block the new one.

   ```yaml
   apiVersion: v1
   kind: PersistentVolume
   metadata:
     name: homelab-restore-data
     labels:
       pg-volume: homelab-restore-data
   spec:
     capacity:
       storage: 10Gi
     accessModes: [ReadWriteOnce]
     persistentVolumeReclaimPolicy: Retain
     local:
       path: /postgres/homelab-restore
     nodeAffinity:
       required:
         nodeSelectorTerms:
           - matchExpressions:
               - key: kubernetes.io/hostname
                 operator: In
                 values: [k3s-server]
   ---
   apiVersion: acid.zalan.do/v1
   kind: postgresql
   metadata:
     name: homelab-restore
     namespace: database
   spec:
     teamId: homelab
     numberOfInstances: 1
     volume:
       size: 10Gi
       selector:
         matchLabels:
           pg-volume: homelab-restore-data
     postgresql:
       # copy version and parameters from postgres-cluster.yaml:
       # recovery stops if max_connections is lower than in the source
       version: "18"
       parameters: {}
     clone:
       cluster: homelab-pgsql
       uid: <UID>
       timestamp: "2026-12-28T15:30:00+05:00"
   ```

4. Wait until the log says `the leader with the lock` (about a minute on 2026-12-28 with 4.5 GB), then look at the data:

   ```sh
   kubectl -n database logs -f homelab-restore-0
   kubectl -n database exec -it homelab-restore-0 -c postgres -- psql -U postgres
   ```

5. Copy what you need, for example one table:

   ```sh
   alias kexec="kubectl -n database exec -i -c postgres"
   kexec homelab-restore-0 -- \
     pg_dump -U postgres -d <db> -t <table> --data-only > rows.sql
   kexec homelab-pgsql-0 -- psql -U postgres -d <db> < rows.sql
   ```

6. Delete the clone, then its folder on the node, which holds a plaintext copy of every database:

   ```sh
   kubectl -n database delete postgresql homelab-restore
   kubectl delete pv homelab-restore-data
   ```

## Roll Back the Whole Cluster

Every database goes back, not only the broken one. Rehearse the chosen time on a clone first.

1. Set `enable_secrets_deletion: false` in `helm-release.yaml` and let Flux apply it. Otherwise the operator deletes the role passwords with
   the cluster and generates new ones.
2. Write down the UID, stop Flux (`flux suspend kustomization apps`) and scale down the applications that use the database.
3. Delete the cluster: `kubectl -n database delete postgresql homelab-pgsql`.
4. On the node `k3s-server`, move the data away. **Spilo ignores `clone` when the data directory is not empty**, and the old directory is the way back:

   ```sh
   mv /postgres/homelab-pgsql /postgres/homelab-pgsql.before-restore
   install -d -o 101 -g 103 /postgres/homelab-pgsql
   ```

5. Release the volume:

   ```sh
   kubectl patch pv homelab-pgsql-data --type json -p '[{"op":"remove","path":"/spec/claimRef"}]'
   ```

6. Apply `postgres-cluster.yaml` with the `clone` section: the same name `homelab-pgsql`, the old UID and the time. Substitute
   `SVC_DATABASE_ADDR` by hand, Flux is suspended.
7. Check the data, commit the `clone` section, resume Flux (`flux resume kustomization apps`) and start the applications.
8. Make a new base backup: `kubectl -n database create job --from=cronjob/walg-backup-homelab-pgsql walg-after-restore`.

The new cluster has a new UID and writes its WAL to a new path, so the old backups stay and the restore can be repeated.
Update the UID in `logical-backup.yaml` only if plaintext dumps of the old operator job are still there.

## Restore from a Nightly Dump

The Zalando operator cannot restore dumps, so this is done by hand. Start a pod with the image, key and MinIO access of the dump job.
It stops by itself after two hours:

```sh
kubectl -n database create job dump-shell \
  --from=cronjob/encrypted-dump-homelab-pgsql --dry-run=client -o json |
  jq '.spec.template.spec.containers[0].args = ["sleep infinity"]' |
  kubectl apply -f -
kubectl -n database wait job/dump-shell --for=jsonpath='{.status.ready}'=1
```

List the dumps and download one, decrypted. The file holds every database in plaintext, delete it afterwards:

```sh
kubectl -n database exec job/dump-shell -- wal-g st ls encrypted
kubectl -n database exec job/dump-shell -- \
  wal-g st cat --decrypt --decompress encrypted/<name>.sql.lz4 > dump.sql
kubectl -n database delete job dump-shell
```

Without the cluster, any machine with `wal-g` built with libsodium will do. Set `WALG_LIBSODIUM_KEY`, `WALG_LIBSODIUM_KEY_TRANSFORM=hex` and
`WALG_FILE_PREFIX` to a directory with the file downloaded from MinIO.

The dump holds all databases and roles. Load it into an empty Postgres (`psql -U postgres -f dump.sql`) and copy the needed database from there.
