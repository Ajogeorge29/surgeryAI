# SurgVU 2026 competition dossier

Verified against the official challenge pages on **2026-08-27**. This is a working summary, not a replacement for the signed participation agreement or live Grand Challenge pages. The current official text wins if it changes.

## Current status and deadlines

The challenge went live on May 8 and is part of EndoVis at MICCAI 2026 in Strasbourg, France.

| Milestone | Official date | Status on 2026-08-27 |
|---|---:|---|
| Registration and training-data release | May 8, 2026 | Opened |
| Preliminary testing starts | July 20, 2026 | Started |
| New-registration deadline | August 15, 2026 | Passed |
| Final test starts | August 21, 2026 | Started |
| Preliminary testing ends | September 2, 2026 | Upcoming |
| Final testing ends | September 6, 2026 | Upcoming |
| Methodology report and all supporting material due | September 13, 2026 | Upcoming |
| Challenge day / winners announced | September 27, 2026 | Upcoming |

The site does not state a time of day/time zone on the Important Dates page. Treat the listed days as hard upper bounds and confirm the phase countdown in the logged-in interface.

### Live participation snapshot

The public Statistics page showed 75 participants and these cumulative submission counts on 2026-08-27: Category 1 preliminary 27, Category 2 preliminary 61, Category 1 final 4, and Category 2 final 4. These are volatile platform counts, not distinct teams or successful submissions.

There is also a site-configuration anomaly: the URL slugged `category-2-prelim-phase` renders a page titled “Category 2 - Final Phase,” while the URL slugged `category-2-final-phase` renders “Category 2 - Prelim Phase.” Confirm that the selected evaluation is the intended phase before uploading.

## Categories

### Category 1 — surgical tool classification and localization

- Semi/weakly supervised tool detection.
- Train from noisy installed-tool presence intervals plus bounding-box labels in the small validation set.
- Predict a class and bounding box for tools in every test frame.
- The homepage additionally describes localizing corresponding tool key-points, while the category/submission pages specify bounding boxes. Use the active container interface and forum clarification as the operational requirement.
- Private test videos are variable length and sampled at 1 Hz.
- Ranking metric: standard COCO bounding-box `mAP@[0.50:0.05:0.95]`.

Bounding-box ground truth normally covers the tool clevis (the jaws' approximate rotation axis). For monopolar curved scissors, tip-up fenestrated grasper, stapler, grasping retractor, and suction irrigator it also includes the tips. Suction irrigator is training support and is excluded from the stated test set. The UI is blurred in test footage, and using UI information for prediction is prohibited.

### Category 2 — surgical visual question answering

- Weakly supervised open-ended VQA over 30-second video clips.
- Training supervision consists of tool-presence intervals, surgical task intervals, and `matched_description` task descriptions—not training Q&A at the scale of the hidden test.
- Each test question has five hidden reference answers; the algorithm emits one answer.
- Primary/ranking score: for each question, compute BERTScore-F1 against each reference using `roberta-large` with baseline rescaling, retain the maximum, then average those per-question maxima across the test set.

The public 2026 evaluator also computes NLI entailment, NLI×BERT, BLEU-4, ROUGE-1/2/L, but its README explicitly identifies only BERTScore-F1 as the challenge ranking metric. The secondary metrics are for analysis/testing. The public repository uses mock ground truth; hidden challenge answers differ. Its evaluator README currently mentions 131 case JSON files and a one-hour, offline evaluation-container timeout; treat these as evaluator implementation details, not a promise about participant runtime or final test size.

The official submission page still contains a stale “more details…stay tuned” note, but the newer 2026 public starter establishes the concrete interface:

```text
/input/endoscopic-robotic-surgery-video.mp4
/input/visual-context-question.json
/output/visual-context-response.json   # one non-empty JSON string
```

## Dataset specification

- 280 long videos from 155 da Vinci robotic surgical training sessions.
- One endoscope channel, 1280×720, 60 fps.
- More than 840 hours and approximately 18 million frames as described by the organizers. The apparent mismatch between 60 fps × 840 hours and “18 million” is because the latter corresponds approximately to a 6 fps sampling; the local originals actually contain about 181 million encoded frames (see the generated audit).
- Up to three installed tools per clip, drawn from 12 stated test tools. Rare extra tool labels occur in training but are not test targets.
- Installed-tool labels are noisy proxy labels from robot system data. An installed tool may be occluded or outside the image.
- `groundtruth_toolname`, not `commercial_toolname`, is the evaluation target grouping.
- Four arms are usually, but not always, ordered left-to-right as USM1 through USM4.
- Task intervals are mutually exclusive in the intended ontology. Any unannotated time is `Other`.
- Test data is hidden, consists of similar training-exercise videos of variable length, and is sampled at 1 fps.

The eight task states are:

1. `Suturing` — robotic suturing skills and clinical application.
2. `Uterine Horn` — retraction and energy/scissor dissection along porcine uterine-horn connective tissue.
3. `Suspensory Ligaments` — blunt soft-tissue dissection at different abdominal depths with camera movement/zooming.
4. `Rectal Artery/Vein` — vessel isolation and advanced tool/imaging use.
5. `Skills Application` — variable, large-scale combinations of skills in clinical scenarios.
6. `Range of Motion` — navigating endoscope/tools through the workspace while avoiding collisions.
7. `Retraction and Collision Avoidance` — navigating tools through a stationary view and performing quadrant movement cycles.
8. `Other` — activity outside structured training and all unannotated intervals.

## Participation and binding rules

The official guidelines state:

1. Participate using the provided dataset.
2. Use challenge data only within challenge scope; do not redistribute it or use it commercially or for publication until public release.
3. Public datasets, including earlier challenge data, may be used for pretraining. Any private pretraining data must be disclosed and publicly released at submission.
4. Submit results as specified and include a final report before the deadline.
5. Participation is team-based even for one person; a person may belong to only one team.
6. Organizers evaluate submissions through Grand Challenge and present results at EndoVis.
7. A successful submission requires the final report, GitHub codebase, and prerecorded presentation by the deadline.
8. Only complete submissions are cash-prize eligible.
9. Category 1 cash eligibility requires outperforming previous 2022–2025 leading methods when reevaluated on the 2026 test set. The prize page distinguishes lower “2026” awards from larger “overall” awards when this threshold is or is not met.
10. Internal Intuitive teams cannot receive prizes.
11. A top-three team must have at least one member attend the challenge and present the method.
12. Participants agree to result comparisons; finalists' information/report may be used in an organizer-led joint paper. Each participating team receives at least one contributing co-author, subject to the number of final teams, while organizers determine author order.
13. SurgVU26 data cannot be used for publications until the challenge-results paper has been submitted for publication.

Joining requires every team member to request access, while only the team lead sends the signed agreement to `isi.challenges@intusurg.com`. The team is then created on Grand Challenge. Data Download remains permission-gated.

## Submission workflow and quotas

A complete submission requires all of the following by the deadlines:

- a successful final-phase algorithm-container run;
- editor access to the final container for Grand Challenge username `aneeqzia_isi`, so organizers can rerun it on follow-up datasets;
- a detailed methodology report emailed to `isi.challenges@intusurg.com`;
- a reproducible GitHub repository and links/disclosures for private/external data or added annotations;
- a prerecorded methodology presentation of at most three minutes, using the linked slide template;
- the report in the organizers' supplied LaTeX template package, following its README exactly.

Build a separate Grand Challenge Docker algorithm for each category. The preliminary phase permits at most **10 attempts per team** for debugging. Only teams with a working preliminary container advance to final testing. The final phase permits **three submissions per team**, with the best score used for the leaderboard.

### Category 1 output contract

The referenced organizer starter reads `/input/endoscopic-robotic-surgery-video.mp4` and writes `/output/surgical-tools.json`. It lists these 14 output identifiers:

```text
needle_driver, monopolar_curved_scissor, force_bipolar, clip_applier,
tip_up_fenestrated_grasper, cadiere_forceps, bipolar_forceps, vessel_sealer,
suction_irrigator, bipolar_dissector, prograsp_forceps, stapler,
permanent_cautery_hook_spatula, grasping_retractor
```

There is a taxonomy inconsistency worth resolving on the forum: the 2026 data page says up to three of 12 possible tools and specifically says suction irrigator is not tested, while the referenced submission starter and public validation COCO schema list 14 identifiers. The mounted seven-video validation subset contains boxes for only eight. Follow the active 2026 algorithm/evaluator socket configuration when it conflicts with prose.

One JSON object per video:

```json
{
  "type": "Multiple 2D bounding boxes",
  "boxes": [
    {
      "corners": [[54.7, 95.5, 0.5], [92.6, 95.5, 0.5], [92.6, 136.1, 0.5], [54.7, 136.1, 0.5]],
      "name": "slice_nr_1_needle_driver",
      "probability": 0.452
    }
  ],
  "version": {"major": 1, "minor": 0}
}
```

Corners start at top-left and continue clockwise. The third coordinate must always be `0.5`. `probability` is detector confidence. Run `python3 scripts/validate_submission.py 1 prediction.json` for structural checks.

### Category 2 output contract

The current 2026 public starter consumes sockets `endoscopic-robotic-surgery-video` and `visual-context-question`, then writes a JSON string to the `visual-context-response` socket. Run `python3 scripts/validate_submission.py 2 prediction.json` for the known structural requirement. Clone/test the official starter before upload because the generic prose page is behind the repository.

## Prizes

Intuitive Surgical sponsors the prizes. A team cannot receive both a 2026 award and an overall award for the same placement; the overall amount applies if the solution beats prior-year methods under the organizers' reevaluation.

| Category | Place | 2026 award | Overall award |
|---|---:|---:|---:|
| Tool detection | 1st | $1,000 | $3,000 |
| Tool detection | 2nd | $500 | $2,000 |
| Tool detection | 3rd | $250 | $1,000 |
| VQA | 1st | $1,000 | $3,000 |
| VQA | 2nd | $500 | $2,000 |
| VQA | 3rd | $250 | $1,000 |

Each category also has a $500 best-methodology-report prize. Its assessment considers methodological clarity/detail and ease of reproducing the submitted container from the GitHub documentation. It is independent of algorithm ranking. The organizers will perform a new robustness analysis and show it on Challenge Day, but it will not change the official ranking.

The homepage advertises prizes totalling “up to $8,500,” but simply summing every maximum overall placement and both report awards in the detailed table produces a different number. The mutual-exclusivity wording may imply an allocation rule that is not fully explained. Treat the detailed prize page and organizer clarification as authoritative for payout expectations.

## Previous winners named by the 2026 site

The organizer's resources page names these prior top threes, which are relevant to the “overall” performance threshold:

| Year/category | 1st | 2nd | 3rd |
|---|---|---|---|
| SurgVU 2024 Category 1 | [PDMYR](https://github.com/SalenGit/surgvu2024-category1-rank1) | [InspireLab](https://github.com/khengyun/surgvu2024_submit) | [MULTIS](https://github.com/soyel7/surtool) |
| SurgVU 2024 Category 2 | [PDMYR](https://github.com/SalenGit/surgvu2024-category2-rank1) | [SurgOPTeam](https://github.com/deel-ai-papers/SurgVU2024-PhaseDetection) | [TeamBCU](https://github.com/bilalcodehub/surgvu24) |
| SurgVU 2025 Category 1 | [PUH-SVU](https://github.com/lukestar-5/surgtoolloc2025) | [Medibot](https://github.com/dxlcnm/surgvu25-cat1-submission) | [PDMYR](https://github.com/SalenGit/surgvu2024-category1-rank1) |
| SurgVU 2025 Category 2 | [Capybara](https://github.com/huuquan1994/surgvu25-cat2-submission) | [UoM-SurgicalAI](https://github.com/mobarakol/UoM_SurgicalAI_SurgVU_Challenge2025) | [Medibot](https://github.com/bravefox12138/surgvu2025vqa/tree/master) |

The same page links the 2022–2025 joint publication, earlier challenge sites, recordings, and top-team submissions for method review.

## Organizers and support

Organizing committee: Aneeq Zia, Rogerio Garcia Nespolo, Max Berniker, Ray Zhang, and Anthony Jarc, all listed under Intuitive Surgical, Inc.

Prefer the challenge forum for questions so answers benefit every team. Direct contact: `isi.challenges@intusurg.com`.

## Operational downloads and templates

- [Participation agreement form](https://drive.google.com/file/d/1ry29hB-YGbLfeN73EfrpaNTmmYR5CbPZ/view?usp=sharing)
- [Final-report LaTeX template package](https://drive.google.com/file/d/1-GG62byTmyrxM3bNkaG0HHrUnk8F_01V/view?usp=sharing)
- [Three-minute presentation slide template](https://www.dropbox.com/scl/fi/nvy5qdm3adzb79twn4roo/VisionChallenge_template-teams.pptx?rlkey=5ggcl86mp00yj5pzp39yfkjvg&e=1&st=8c6mp2ty&dl=0)
- [Public Category 2 sample ZIP](https://storage.googleapis.com/isi-surgvu/SURGVU25_cat_2_sample_set_public.zip)
- [MONAI/NVIDIA SurgToolLoc tutorial](https://github.com/Project-MONAI/tutorials/tree/main/competitions/MICCAI/surgtoolloc)
- [Grand Challenge algorithm-container documentation](https://grand-challenge.org/documentation/create-your-own-algorithm/)
- [2022–2025 joint challenge paper](https://arxiv.org/abs/2305.07152)

## Official sources

- [Home and overview](https://surgvu26.grand-challenge.org/surgvu26/)
- [Getting started](https://surgvu26.grand-challenge.org/getting-started/)
- [Challenge guidelines](https://surgvu26.grand-challenge.org/challenge-guidelines/)
- [Important dates](https://surgvu26.grand-challenge.org/important-dates/)
- [Challenge categories](https://surgvu26.grand-challenge.org/challenge-categories/)
- [Data description](https://surgvu26.grand-challenge.org/data-description/)
- [Evaluation criteria](https://surgvu26.grand-challenge.org/evaluation-criteria/)
- [Submission instructions](https://surgvu26.grand-challenge.org/submission-instructions/)
- [Prizes](https://surgvu26.grand-challenge.org/prizes/)
- [Organizing committee](https://surgvu26.grand-challenge.org/organizing-committee/)
- [Previous challenge resources](https://surgvu26.grand-challenge.org/previous-challenges-resources/)
- [Live challenge statistics](https://surgvu26.grand-challenge.org/challenge/statistics/)
- [2026 Category 2 public evaluator and starter](https://github.com/isi-challenges/surgvu26-category-2-eval-public)
- [Category 1 evaluator referenced by organizers](https://github.com/isi-challenges/surgvu24-category-1-eval)
- [Category 1 sample submission container](https://github.com/isi-challenges/surgvu2025-category1-submission)
- [Category 2 sample submission container](https://github.com/isi-challenges/surgvu2025-category2-submission)

Run `make competition-snapshot` to record current page status, titles, sizes, and SHA-256 hashes. The snapshot intentionally does not republish the full site text.
