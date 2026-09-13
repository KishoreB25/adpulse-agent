# Buy or Wait? — 8-Phase Implementation Master Plan

## Architecture: Hybrid LLM + Deterministic Pipeline

This folder contains 8 detailed phase documents, each serving as **agent-to-agent instructions** — a complete specification of what to build, how to build it, and how to verify it works.

## Phase Overview

| Phase | Title | What We Build | LLM Needed? |
|---|---|---|---|
| [Phase 1](phase1.md) | Project Setup & Data Ingestion | Environment, dependencies, CSV loaders, data models | No |
| [Phase 2](phase2.md) | Image Amount Extraction | Vision AI pipeline to extract amounts from 16 PNGs | Yes (16 calls) |
| [Phase 3](phase3.md) | Message Effect Parsing | LLM pipeline to parse 215 messages into structured effects | Yes (~215 calls) |
| [Phase 4](phase4.md) | Financial State Reconstruction | Event dedup, conflict resolution, recurrence detection | No |
| [Phase 5](phase5.md) | 90-Day Balance Forecasting | Forward balance projection with safety constraints | No |
| [Phase 6](phase6.md) | Plan Generation & Ranking | Generate all feasible plans and rank them | No |
| [Phase 7](phase7.md) | Spending Changes & Final Decision | Identify spending changes, determine status, verify output | No |
| [Phase 8](phase8.md) | Validation, Packaging & Submission | Score against samples, generate usage report, create code.zip | No |

## Pipeline Flow

```
Phase 1 (Setup) → Phase 2 (Images) → Phase 3 (Messages)
                         ↓                    ↓
                   image_amounts.json    message_effects.json
                         ↓                    ↓
                    Phase 4 (State Reconstruction)
                              ↓
                    Phase 5 (90-Day Forecast)
                              ↓
                    Phase 6 (Plan Generation)
                              ↓
                    Phase 7 (Final Decision)
                              ↓
                    Phase 8 (Validate & Submit)
                              ↓
                         output.csv
```

## Key Design Decisions

1. **LLM calls are isolated to Phases 2-3** and cached as JSON — the rest is pure Python
2. **Each phase is independently testable** — you can validate Phase N before moving to N+1
3. **The 25 sample requests serve as ground truth** — score against them after each phase
4. **All financial math is deterministic** — same input always gives same output
