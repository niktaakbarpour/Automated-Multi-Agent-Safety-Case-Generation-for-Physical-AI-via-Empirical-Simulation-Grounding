# Plot data and restricted input contracts

Empirical values are read directly from the public repository checkout. No raw recordings, private reviewer forms, reviewer identifiers, restricted evidence maps, model weights, credentials, or remote data are copied here.

F07 authorized input CSV schema: `group_id,condition,frame,elapsed_seconds,object_z_m,table_support,floor_contact,robot_contact,source_artifact,source_sha256`. `condition` must be perturbation or sham; frame IDs and source checksum are required; contact/support values may be blank for unresolved observations. A separate approved-label file must bind each group to the human-reference result. Generation must stop on missing source hashes or missing approved labels.
