"""Feature registry: every app key and feature key in one place.

A store can switch apps and features on or off (tables store_apps and
store_features). When a store has no row for a key, the default below is used.
"""

from dataclasses import dataclass
from enum import StrEnum


class AppKey(StrEnum):
    ASSORTMENT = "assortment"
    STOCK = "stock"
    PRICING = "pricing"
    ASSISTANT = "assistant"


@dataclass(frozen=True)
class App:
    key: AppKey
    label: str
    default: bool


@dataclass(frozen=True)
class Feature:
    key: str
    app: AppKey
    label: str
    default: bool


APPS: dict[str, App] = {
    app.key: app
    for app in [
        App(AppKey.ASSORTMENT, "Assortment", True),
        App(AppKey.STOCK, "Stock", True),
        App(AppKey.PRICING, "Pricing", True),
        App(AppKey.ASSISTANT, "AI Assistant", True),
    ]
}

FEATURES: dict[str, Feature] = {
    feature.key: feature
    for feature in [
        Feature("assortment.bought_together", AppKey.ASSORTMENT, "Bought together", True),
        Feature("assortment.bundles", AppKey.ASSORTMENT, "Bundles", True),
        Feature("assortment.recommendations", AppKey.ASSORTMENT, "Recommendations", True),
        Feature("assortment.shelf_suggestions", AppKey.ASSORTMENT, "Shelf suggestions", True),
        Feature("assortment.branch_comparison", AppKey.ASSORTMENT, "Branch comparison", True),
        Feature("assortment.seasonal_view", AppKey.ASSORTMENT, "Seasonal view", True),
        Feature("stock.forecast", AppKey.STOCK, "Demand forecast", True),
        Feature("stock.reorder_list", AppKey.STOCK, "Reorder list", True),
        Feature("stock.stockout_alerts", AppKey.STOCK, "Stock-out alerts", True),
        Feature("stock.dead_stock", AppKey.STOCK, "Dead stock", True),
        Feature("stock.velocity", AppKey.STOCK, "Fast and slow items", True),
        Feature("pricing.margin_view", AppKey.PRICING, "Margin view", True),
        Feature("pricing.cost_alerts", AppKey.PRICING, "Cost change alerts", True),
        Feature("pricing.price_sensitivity", AppKey.PRICING, "Price sensitivity", True),
        Feature("pricing.suggestions", AppKey.PRICING, "Price suggestions", True),
        Feature("assistant.chat", AppKey.ASSISTANT, "Chat", True),
        Feature("assistant.daily_brief", AppKey.ASSISTANT, "Daily brief", False),
        Feature("assistant.whatsapp", AppKey.ASSISTANT, "WhatsApp", False),
    ]
}
