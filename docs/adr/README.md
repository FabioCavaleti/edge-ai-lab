# Architecture Decision Records (ADRs)

This directory contains the significant technical decisions made in this project.

## Why this exists

Code shows what was built, but not why. ADRs freeze the reasoning behind the code: constraints, options, the choice, and the consequences.

## The rules

- One decision per file, numbered sequentially.
- The decision itself is immutable once accepted. If a decision is reversed or replaced, write a new ADR.
- Factual corrections are allowed in place, as a dated note marking what was wrong and what replaced it. Getting a mechanism wrong and later learning better is not a new decision, and hiding the correction would make the record less useful, not more.
- Preferably written at decision time.
- Only decisions that are hard to reverse should earn an ADR. If everything is an ADR, nothing is.
- Every ADR should discuss the consequences, trade-offs, and downsides, not only the benefits.

## How to write one

- Copy `TEMPLATE.md`, take the next number, and fill in the sections. Keep it short and simple. Link it in the index here.

## Index

| ADR                                 | Title                          | Status   | Chapter    |
| ----------------------------------- | ------------------------------ | -------- | ---------- |
| [0001](0001-jetpack_version.md)     | JetPack Version                | Accepted | setup      |
| [0002](0002-docker-base-image.md)   | Docker Base Image              | Accepted | docker-gpu |
| [0003](0003-gpu-inference-stack.md) | Choosing a GPU inference stack | Accepted | docker-gpu |

_(Update this table with every new ADR.)_
