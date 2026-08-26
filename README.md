# surgeryAI — SurgVU 2026 workspace

Reproducible data-audit and submission-boilerplate repository for the [SurgVU 2026 Grand Challenge](https://surgvu26.grand-challenge.org/surgvu26/).

## Start here

- [SurgVU26 competition dossier](docs/COMPETITION_2026.md): verified 2026 dates, categories, metrics, rules, prizes, Docker contracts, and official sources.
- [Generated data audit](reports/DATA_AUDIT.md): full local statistics, integrity results, caveats, and plots.
- [Machine-readable audit](reports/data_audit.json) and [CSV tables](reports/tables/).

As of 2026-08-27, final testing is active. It ends September 6; the complete methodology package is due September 13; Challenge Day is September 27. New registration closed August 15.

## Verified local inventory

| Path | Observed contents | Audit result |
|---|---|---:|
| `../surgvu24_videos_only/surgvu24` | Original per-case MP4 parts | 280 valid MP4s, 155 cases, 323.84 GiB, 837.79 h |
| `../surgvu24_labels_updated_v2/labels` | Per-case `tasks.csv` and `tools.csv` | 1,178 task rows; 12,101 raw tool rows |
| `../SURGVU25_cat2_train_labels/SURGVU25_train_labels` | VQA-enriched labels | 3,673 raw task rows; 8,885 tool rows |
| `../cat1_test_set_public` | Seven 1 fps clips plus COCO/Grand Challenge boxes | 5,178 images; 11,323 valid boxes; 8 observed classes |
| `../SURGVU25_cat_2_sample_set_public` | Short clips, questions, and five references each | 11 clips; 55 reference answers |

The audit reads MP4 container metadata without decoding 326 GB of pixels. All 280 real files are AVC (`avc1`), 1280×720, and 60 fps, totalling 180,962,317 encoded frames. It ignores 280 macOS `._` sidecars.

Important: `case_071_video_part_001.mp4` is absent, while a 1.8 GiB `.gstmp` partial-download file remains and labels reference part 1. Redownload that part before training. This also explains some invalid-interval audit entries.

## Dataset facts that affect modelling

- Use `groundtruth_toolname`, not `commercial_toolname`, for tool targets.
- Tool intervals mean installed presence. They are noisy and do not guarantee visibility.
- Unannotated task time is `other`.
- Normalize task capitalization and whitespace.
- The 2025 task CSVs contain 1,823 exact duplicates; the older 2024 tool CSVs also contain rows duplicated under different `index` values. The generated modelling statistics ignore bookkeeping-only duplicates.
- Raw tool data contains blanks, `nan(camera in)`, and rare tools outside the stated 12-class test taxonomy.
- Several source intervals are reversed, negative, overlap, exceed available parts, or otherwise fail validation. Do not silently repair them; inspect [data_issues.csv](reports/tables/data_issues.csv).
- Split by `case_NNN`, never frames or video parts, to prevent temporal/session leakage.
- The official page says the Category 2 reference download contains 10 samples, while the mounted archive contains 11. The audit reports what is actually present.

## SurgVU26 at a glance

Category 1 is semi/weakly supervised tool detection trained from noisy installed-tool labels and a small bounding-box validation set. Hidden test videos are sampled at 1 fps and ranked with COCO `mAP@[0.50:0.05:0.95]`.

Category 2 is open-ended VQA over 30-second clips. One generated answer is compared with five references; the maximum baseline-rescaled `roberta-large` BERTScore-F1 is retained per question and averaged across questions. The public evaluator computes extra analysis metrics, but only BERTScore-F1 ranks the challenge.

See [COMPETITION_2026.md](docs/COMPETITION_2026.md) before making submission or data-use decisions. It records all 13 official rules, submission quotas (10 preliminary, 3 final), mandatory report/GitHub/three-minute video, container editor access, prize tiers, data restrictions, and publication conditions.

## Repository layout

```text
surgeryAI/
├── docs/COMPETITION_2026.md
├── reports/
│   ├── DATA_AUDIT.md
│   ├── data_audit.json
│   ├── plots/*.svg
│   └── tables/*.csv
├── scripts/
│   ├── generate_data_audit.py
│   ├── snapshot_competition.py
│   └── validate_submission.py
├── src/surgeryai/
│   ├── audit.py
│   ├── cli.py
│   ├── data.py
│   ├── mp4.py
│   ├── plots.py
│   └── report.py
└── tests/
```

## Setup and commands

The audit/report path uses only Python's standard library.

```bash
cd surgeryAI
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -e '.[dev]'

make audit                 # fast label/file summary to stdout
make report                # regenerate JSON, CSV, Markdown, and SVG plots
make competition-snapshot  # record status/hash of every official page
make test
```

Validate candidate outputs:

```bash
python3 scripts/validate_submission.py 1 category1_prediction.json
python3 scripts/validate_submission.py 2 visual-context-response.json
```

Known-valid minimal structures are in [`examples/category1_prediction.json`](examples/category1_prediction.json) and [`examples/category2_prediction.json`](examples/category2_prediction.json).

The Category 2 validator implements the current 2026 public starter contract. Always run the organizer container locally before upload.

## Secrets

The workspace-root `.env` contains the Hugging Face credential under `hf`. It was not displayed, copied, or committed. `.env`, model artifacts, data, and videos are ignored. Runtime code may accept the existing `hf` name and conventional `HF_TOKEN`; never embed a token in source, notebooks, Docker layers, reports, or logs.

## Sources and license caution

The competition dossier links every official 2026 page and organizer repository. Run the snapshot script to detect later website changes. The upstream public dataset repository identifies CC BY-NC-SA 4.0, while challenge-access files are additionally governed by the signed agreement and 2026 rules. Do not redistribute the mounted data.
