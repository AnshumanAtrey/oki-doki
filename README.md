# Elites v1 — Repo Guide

Monorepo for the desktop companion creature project. Use this file to find which folder contains which markdown.

## Folder map

| Folder | Markdown inside | What it is |
|--------|----------------|------------|
| `/` | `README.md` | This file — top-level guide to the repo. |
| `agent/` | `README.md` | Python daemon overview, module layout, how to run it. |
| `firmware/` | `README.md` | ESP32 PlatformIO project — LED eyes + 2 servos, protocol notes. |
| `web/` | `README.md`, `AGENTS.md`, `CLAUDE.md` | Next.js app. `README.md` = setup. `AGENTS.md` / `CLAUDE.md` = agent/assistant instructions for working in the web app. |
| `shared/` | `README.md` | Supabase schema + RLS policies explained. |
| `resources/` | `OKI-DOKI.md`, `brochure.md`, `scraped.md` | Raw reference material: notes, brochure text, scraped content. |
| `resources/research/` | `SYNTHESIS.md`, `emerging-products.md`, `frontier-ideas.md`, `funding-landscape.md`, `hackathon-winners.md`, `omi-architecture-analysis.md` | Market and technical research. `SYNTHESIS.md` is the summary of the rest. |
| `resources/strategy/` | `idea-evaluation.md`, `partner-tools-primer.md`, `playbook.md` | Product/strategy docs — idea scoring, partner tooling primer, execution playbook. |

## Quick links

- Start here → [`resources/research/SYNTHESIS.md`](resources/research/SYNTHESIS.md) for the research summary.
- Then → [`resources/strategy/playbook.md`](resources/strategy/playbook.md) for the plan.
- Code entry points: [`agent/README.md`](agent/README.md), [`firmware/README.md`](firmware/README.md), [`web/README.md`](web/README.md).
