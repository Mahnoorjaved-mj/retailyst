# 0001 – Modular monolith

Date: 2026-12-06
Status: Accepted

## Context

Retailyst has one parent platform and four child apps (Assortment, Stock, Pricing, AI Assistant). All of them use the same stores, users and sales data. The team is small and the project lasts one year.

## Decision

Build one modular monolith:

- One FastAPI backend with one entry file (`main.py`).
- One React + Vite frontend.
- One PostgreSQL database.
- Code split into clear modules by app.

## Why

- One login, one database and one deploy are much simpler than many services.
- Apps share data directly, without calls between services.
- Easy to run on one laptop and in free CI.
- Microservices would add network calls, more config and more hosting cost with no real benefit at our size.
- Clear module borders still let us split an app out later if needed.

## Consequences

- All apps are deployed together. A bug in one app can affect the others, so CI must pass before merge.
- We must keep module borders clean: apps do not import from each other.
- Shared code goes in `shared/` or `core/` only, with a teammate review.
