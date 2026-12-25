# Timeline evidence audit, December 25, 2026

The snapshot was captured December 14, 2026; its Dashboard data date is December 12. This release uses the saved responses and makes no new request to the source.

| Evidence | Before | After |
|---|---:|---:|
| Source rows retained in raw snapshot | 24,467 | 24,467 |
| Normalized project IDs | 1,779 | 1,779 |
| Dated Dashboard event IDs | 15,551 | 15,551 |
| Excluded rows with IDs and reasons in a normalized file | 0 | 8,916 |
| Undated rows marked not applicable by the source | Counted only within the undated total | 8,364 |
| Undated rows without that flag | Counted only within the undated total | 503 |
| Rows with no parent action | Counted only | 49 |

The new file is `data/projects/excluded.json`. All dated event IDs and their original date fields are retained. The source not-applicable flag is now preserved on 304 dated rows. Six clock records change because source-marked not-applicable dates no longer supply timing evidence; statutory result classifications remain unchanged. The 49 rows without an action ID are excluded from the dated sequence even if another field contains a date. Source date fields are retained on every excluded row.

Actual means reported completion. Target is the agency’s current planned date; baseline is its original planned date. Neither is a statutory deadline. Invalid dates and completion dates after the snapshot data date retain their existing flags and cannot finish a clock.

For the existing 582 open projects, the display retains 82 unknown-date rows, 3,094 not-applicable rows, 23 rows without a parent action, one dated-source row whose dates are unusable, and 147 source-marked not-applicable rows that also report dates. These records sit outside the scored chronological steps and never enter delay or completion calculations. Previously, 48 of those dated not-applicable rows appeared late across 47 open projects. For 23 projects they were the only late rows. Those lateness inferences are removed while the source dates remain visible. The source Dashboard category is displayed without inferring statutory coverage from a transparency listing.

## Saved response checks

| Response file | SHA-256 of decompressed body | Bytes |
|---|---|---:|
| 1d2e6dc17cf44e6f5399de6d211d004b03cad7b5f74f6b9e9d7a0c8d592f2a2e.gz | 0d43ce622b064ee85a07df7fa8849a4609260d09cc2ad03074d79bbea7818db0 | 16 |
| 9ba2de2c429f9b8501697ce73fb70df479c66b83e6e553609cf9f7332dfc1f54.gz | 35712f142dbe0212f2c2e8561f7ed2a8b91f0bbb1bb594a6cb69e956b06004c5 | 7616349 |
| 4c15cbefd2db6092205fee783daeee4d71c6148afb0cbbc9c6a0fb06d81a3226.gz | b50947a3fda0c8bde2b7766c675e0370c6f986e4fdaff438a6982639bd79698b | 7780783 |
| 8e51cba4f0bbdd31d380bd3be719d28e8185381a27b0b91223dc72a433580da6.gz | d7dbf8be5b1323cff090972ddef6a57794d428266fc9689c50252b06bf5436e4 | 7699894 |
| ca7c22b32dd9ce9efd4cec0f83663b74cf30ce7299db31a4926a99d5de399df4.gz | 2a57d50df80b1f61fe118c91d4801efebe74716d2300935d21fb4564098b3840 | 6648010 |
| 150487a3fe851c39a2df351976ed3bb929a75d53c8344fe407fcc0bdac389bf7.gz | 6e90879eaf7ff60e1b3a983a49cad1fa385f2e645b75853cc4f49496b30634a9 | 7769557 |

## Limits

The snapshot is not a live feed. Unknown dates do not establish completion, zero duration, delay, or a missed deadline. A not-applicable flag is the source’s designation; this audit does not independently decide applicability. The 8,364 template rows remain available as evidence rather than being presented as unfinished work.

The current-law issued-permits card remains tied to passed section 1401: November 6 eligibility, a separate bad-faith showing for enhanced recovery, and the qualifying judgment required for payment. Its regression checks the complete saved passages and enrolled-source links. Historical September draft analysis and the pending status of S. 5848 are preserved. No new statutory research was conducted.
