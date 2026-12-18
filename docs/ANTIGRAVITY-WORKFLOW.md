# Antigravity workflow: Meta and Combo Finder

Worktree: `/Users/cream3.14/.codex/worktrees/antigravity-meta/Beyblade-X-Deck-Recommender`
Branch: `codex/antigravity-meta`
Starting revision: `a67529e` on December 17, 2026. Verify current Git state before work.

## Goal and first assignment

Use the updated `data/local/DESIGN_WANTS.md` in this worktree as the product plan. Start with a source-backed, read-only eligible 3on3 Blade statistics query in a **new module** such as `app/meta_repository.py`, with focused tests in a new `tests/test_meta_repository.py`. Count reported build observations and distinct events separately; apply the existing stage eligibility rule and document the share denominator. Include integrated and CX builds as complete observed assemblies without creating ratchets. Return source/event coverage needed for honest UI labels. Do not wire an endpoint or UI until the Codex agent confirms shared-file ownership.

After that slice, investigate reusable sprite sources and record URLs, licenses, attribution requirements, and part mappings in a new local research file. Do not add third-party images to Git until rights are verified. The deterministic fallback can be implemented independently.

## Isolation and file ownership

- Work only in this worktree. Do not switch or reset the main checkout or run `git stash` there.
- At worktree creation, the main checkout had ongoing work in `app/domain/assemblies.py`, `app/domain/assembly_ranking.py`, `app/repository.py`, `app/static/app.js`, `tests/browser/`, `tests/conftest.py`, `tests/test_capacity_oracle.py`, `tests/test_simple_ratchets.py`, and `tests/test_simple_web.py`. Treat these paths as conflict-prone even if main commits them later. Do not edit them in this branch until ownership is explicitly coordinated.
- Treat `app/main.py`, `app/templates/index.html`, and `app/static/style.css` as shared integration points. Ask the Codex agent to coordinate before editing them, because another task may reach them while you work. New modules and new tests are available for the first assignment.
- Do not copy the main checkout's working files into this branch. Integrate later by reviewing commits and cherry-picking or merging after the main agent's work is committed. Resolve conflicts deliberately; never overwrite another agent's changes.
- Make small logical commits after appropriate tests. Do not push, publish, deploy, or rewrite history without user authorization. Keep `data/local/` private and untracked.

## Product and evidence rules

- Keep the current exact-combo ranker and `POST /recommendations` scoring unchanged. The frozen comparison remains governed by `docs/RECOMMENDATION-FREEZE.md`.
- Meta and Combo Finder are read-only views over imported reports. Default to eligible 3on3 observations using `observation_eligible()`. Label broader imported reports explicitly. `All imported` describes local coverage, not the entire competitive scene.
- Do not call observations decks or battle wins. Placement is finisher association. Show counts, denominators, date bounds, source coverage, and sparse/unknown states.
- Preserve exact integrated/CX component layouts. Do not fabricate ratchets or infer missing assembly metadata.
- Keep raw captures, private inventory, database contents, and research notes under ignored `data/local/`. Do not import post-freeze evaluation data or run frozen rankers as part of this UI work.
- Hard $0 budget: no paid services, AWS deployment, or paid model calls.

## Verification and handoff

- Follow the repository `AGENTS.md`: prefix shell commands with `rtk`, use `rtk proxy` for unsupported commands, use `apply_patch` for edits, and preserve unrelated work.
- Run focused tests and the appropriate regression checks before each commit; run `rtk proxy .venv/bin/python scripts/check_secrets.py --staged` before committing. If the isolated worktree lacks the existing `.venv` or database, report the exact blocker rather than claiming tests passed.
- Give the Codex agent commit hashes, changed paths, tests run, data definitions, and unresolved questions. Pause before any shared-file integration so the active main-checkout changes can be incorporated safely.
