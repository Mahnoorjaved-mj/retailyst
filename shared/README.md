# Shared

Code used by more than one app. Keep app-specific code in the app's own folder (`assortment_app/`, `stock_app/`, `pricing_app/`, `assistant_app/`), not here.

## Folders

| Folder | What goes here |
|--------|----------------|
| `backend/` | Python helpers used by more than one app |
| `frontend/components/` | UI components: `Button`, `Card`, `Input`, `Spinner`, `Alert`, `PageHeader`, `AppPlaceholder` |
| `frontend/lib/` | API client with automatic token refresh, token storage, app info types |

## How to import (frontend)

Use the `@shared` alias:

```ts
import { Button, Card, api } from "@shared/index";
import { AppPlaceholder } from "@shared/components/AppPlaceholder";
```

## Rule

Every change in `shared/` affects all apps. Changes need a review from a teammate. See [docs/conventions.md](../docs/conventions.md).
