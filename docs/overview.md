# Overview

Purpose: Explain what Retailyst is, who it is for and what problem it solves.

## In one sentence

Retailyst is a multi-tenant SaaS platform that works as a data analyst for medium-size retail stores.

## Project context

- Final Year Project (FYP) at Muhammad Ali Jinnah University (MAJU), Karachi.
- Duration: one year (December 2026 to July 2027).
- FYP-1 ends in February 2027. FYP-2 runs from February to July 2027.

## The problem

- Medium-size stores record every sale in their POS (point of sale) system.
- They do not use this data to make decisions.
- They guess what to stock, what to reorder and what price to set.
- They cannot afford a data analyst or large business software.

## Who it is for

| Store type | Size |
|------------|------|
| Supermarkets | 1 to 20 branches |
| Pharmacy chains | 1 to 20 branches |
| Bakery chains | 1 to 20 branches |

## Users

| Role | What they do |
|------|--------------|
| Super admin | Our team. Creates stores, turns apps on or off. Has no store of their own. |
| Store admin | The owner or manager. Manages branches, users and settings for one store. |
| Staff | Uses the apps they are given access to, for the branches they are given. |

## The product

One parent platform ("core") and four child apps. All of them use the same data.

| Part | What it does |
|------|--------------|
| Core | Login, stores, branches, users, app switches, audit log, Data Hub for uploads, POS webhook. |
| Assortment | Finds products bought together, suggests bundles and shelf placement. |
| Stock | Forecasts demand, builds reorder lists, warns about stock-outs and dead stock. |
| Pricing | Shows margins, warns about cost changes, suggests prices within owner rules. |
| AI Assistant | Answers questions in plain language, gives a daily brief. |

## Main ideas

- Many stores share one system. Each store sees only its own data.
- The store ID always comes from the logged-in user, never from the request.
- Each app can be turned on or off per store.
- The system suggests. The owner decides. Nothing changes in the POS automatically.
- Free tools only until deployment in July 2027.

## Where to go next

- How it is built: [architecture.md](architecture.md)
- How to run it: [setup.md](setup.md)
- When things happen: [roadmap.md](roadmap.md)
