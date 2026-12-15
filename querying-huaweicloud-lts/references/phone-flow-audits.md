# Phone-change FLOW audits

- Query both RPC result modules and underlying DAO modules. A single successful change may emit multiple SQL/result/extension/encrypted-data logs; count successful writes by RPC completion and traceid, not total FLOW rows.
- Interpret `pphone` by module and source, never by its name alone. In dy_auth `update_phone_privacy`, it is `encrypted_phone` for the new value. In `update_phone_and_status_privacy`, the caller sets `UserPrivacyInfo.phone` from the pre-update database value, so `pphone` represents the old phone. `update_user_info_for_manager*` can record explicit `old_phone`; `delete_phone_2_uid_mapping` can log the removed old mapping. These paths need not run for a simple phone update.
- Use explicit module OR lists or supported prefix wildcards. LTS disallows leading wildcards; do not use `module_name:*phone*`.
- Mask phone fields before printing and exporting, including malformed inputs, country prefixes, separators, SQL literals, and ciphertext. Do not normalize a malformed input into a valid-looking phone. Exclude password/secret-key/Token fields and phone ciphertext from exports.
- Distinguish request value, SQL execution success, RPC success, and original-phone confirmation. A later successful write does not independently prove restoration to the attack-time baseline.
