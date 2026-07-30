# Agentic Architect Challenge

This repository contains my complete answer to the Agentic Architect Challenge.
The challenge has three parts. Each part lives in its own folder, complete with
code and documentation.

## Part 1 — System Design & Critical Thinking

A system design for an agentic system that processes customer support emails
(classification, drafting replies from a knowledge base, routing critical issues
to human agents, and preventing hallucination about the refund policy).

The answer is in the [`Part-1/`](Part-1/) folder as a PDF document.

## Part 2 — Technical Implementation

Fixing a scraping and summarization script that fails on complex pages or long
content: identifying the bottleneck, fixing the scraping logic, and adding a
guardrail so the summary stays concise.

The answer and instructions are in [`Part-2/`](Part-2/) (see the [README](Part-2/README.md)).

## Part 3 — Practical Evaluation

A question answering agent over a single document, with conversation memory and a
calculator tool that the agent decides to call only when needed.

The answer and instructions are in [`Part-3/`](Part-3/) (see the [README](Part-3/README.md)).

## Note

The `.env` files containing API keys are intentionally included only to make it
easier for the reviewer to run the submission without setup. In a real project,
credentials must never be committed.
