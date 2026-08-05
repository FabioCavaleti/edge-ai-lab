# ADR-0001: JetPack Version

**Status:** Accepted
**Date:** 2026-07-15
**Chapter:** setup

## Context

The JetPack version running on a Jetson changes many things. Of course, it is not hard to change it, but migrating an application to a different JetPack version can be very hard. Some things, such as GPU drivers, are tied to the JetPack version, so deciding which JetPack version to use in the project is the perfect first ADR.
Since this is a learning lab, access to the newest stack and opportunities for experimentation outrank production maturity. Also, the project's goal is to document useful information publicly, so I prefer a version with greater longevity.

## Options considered

I have three options here: JetPack 5, JetPack 6, and JetPack 7. I think the minor version is not that relevant to this project, so I can focus on the major versions.

_(Note added after ADR-0002 and ADR-0003: this turned out to be wrong. CUDA minor-version mismatches between host, container, and prebuilt wheels — 13.2 vs. 13.3, `cu130` wheels vs. an actual 13.3 runtime — became a recurring source of real friction in this chapter. The major-version decision below still stands, but "minor version doesn't matter" does not.)_

1. **JetPack 5** — JetPack 5 is relatively old and stable. Downside: From my experience, JetPack 5 is very different from the most recent versions. It lacks many tools and features that NVIDIA added, so I do not think it is a good idea to proceed with this option.
2. **JetPack 6** — I consider JetPack 6 the most reliable version for production. It has most of the new features NVIDIA is creating, it is stable, and it is the version I am most familiar with. Downside: Although it has production maturity, it does not have the most recent stack and tools.
3. **JetPack 7** — It is the most recent version, with the most recent features and tools. Downside: It can be hard to find good documentation and auxiliary tools because it is relatively new. Also, some useful tools may not be available yet.

## Decision

I am going to adopt JetPack 7 because this project is focused on learning and experimentation. It will be great to test and play with the latest features and tools NVIDIA is creating. More specifically, I am going to use NVIDIA JetPack 7.2, which uses Jetson Linux BSP R39.2.0. It is based on Ubuntu 24.04 and kernel 6.8, and it supports both the Orin and Thor Jetson families.

## Consequences

**Gains:**
- The ability to use the latest features and tools NVIDIA is creating.
- This version will probably remain relevant longer than the previous ones.

**Costs / risks accepted:**
- It will be harder to find good documentation, at least initially.
- Some tools are still focused on the R36 BSP family (JetPack 6), and they might need some time to migrate to the R39 BSP family (JetPack 7).
- Firmware prerequisite: a device on pre-36.x firmware needs the JetPack 6.x update path before the 7.2 ISO will boot.

**Revisit when:**
Revisit if a tool required by a chapter has no R39-compatible release after reasonable effort, or if a chapter's goal becomes impossible on JetPack 7. Fallback: JetPack 6 / R36.
