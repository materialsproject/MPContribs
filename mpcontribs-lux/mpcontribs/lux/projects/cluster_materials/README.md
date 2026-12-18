# Cluster Materials

Schemas for contributed cluster properties, selected flat-band results cited to
[Neves et al. (2024)](https://doi.org/10.1038/s41524-024-01220-x), and optional
atom memberships used by Cluster Explorer. Native Materials Project and Battery
Explorer properties are retrieved separately; `hasBatteryData` records membership
in the reviewed Battery Explorer snapshot.

## Contribution components

`ClusterMaterial` describes the main contribution data. The contribution's
identifier is its material MP ID; each table row includes the same `materialId`.

| Table | Row model | Contents |
| --- | --- | --- |
| `clusters` | `Cluster` | One cluster instance: size, mean distance, ordered comma-separated elements, connectivity flags and optional `symbol`. |
| `clusterPointGroups` | `ClusterPointGroup` | Source cluster-type labels and their Schoenflies symbols. |
| `clusterMemberships` (optional) | `ClusterMembership` | One atom and periodic image belonging to a cluster instance. |

`averageDistance` and `minimumAverageDistance` are in angstroms. Flat-band
`latticeDimensionalities` and `latticeIds` are comma-separated strings.

Use the pandas-based `validate_material(main, clusters, cluster_groups,
cluster_memberships=None)` helper to check relationships across these components.
The table models describe individual rows; they are not nested main-data fields.

## Pinned structures and atom memberships

`coreStructureId` is the saved structure-origin task ID, with an `mp-` prefix
for both numeric and encoded IDs. The viewer retrieves that task's final
structure through `materials.tasks`. `siteIndex` refers to its original site
order. The changing material Summary structure is not the reference for a pinned
membership table.

Membership rows contain seven columns:

| Column | Meaning | Bounds |
| --- | --- | --- |
| `materialId` | Parent contribution identifier | MP ID |
| `clusterIndex` | Zero-based row position in the source `clusters` table | 0–31 |
| `memberIndex` | Zero-based atom order within that cluster | 0–15 |
| `siteIndex` | Site in the saved task structure | 0–255 |
| `imageA`, `imageB`, `imageC` | Integer translations along its lattice vectors | −2…2 |

Cluster and member indices must be contiguous and retain source order. Each
site/image combination is unique within a cluster. Integral numeric API
representations are accepted within the field bounds. A complete table covers
every source cluster, with at most 512 atom rows per contribution. Coordinates,
elements, point groups and distances are obtained from the task structure and
source tables rather than repeated in membership rows.

## Optional symbols and availability

Legacy or unavailable records may omit memberships and `Cluster.symbol`. An
empty CSV/API symbol string or pandas missing scalar (`NaN`, `pd.NA`, `NaT`)
is normalized to `None`. This supports default CSV parsing and nullable string
columns. Non-empty symbols retain their length constraints and must occur in
`clusterPointGroups`.

When memberships are supplied, `coreStructureId` and a non-null symbol on every
cluster are required. The symbols must cover the source point-group rows,
including repeated symbols. Multiple cluster instances can share a symbol;
this does not assign a unique X-label to an instance.

A valid membership table enables highlighting. The optional
`highlightingUnavailableReason` describes records without available highlighting
and cannot accompany memberships. Custom structure/source hashes, a
`ClusterHighlighting` object and `pointGroupRow` are not published schema fields.
Scientific certification remains an offline preparation step; the normal
MPContribs table metadata is used for table reads.
