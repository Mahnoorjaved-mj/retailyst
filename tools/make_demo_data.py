"""Make a demo grocery store as CSV files for the Data Hub and the Retailyst apps.

What it makes
-------------
A made-up Pakistani grocery supermarket with 3 branches (BR01, BR02, BR03; BR01 is the busiest).
The script writes five files into the output folder:

* ``products.csv`` - about 300 products in 12 categories (SKU, name, category, unit, cost).
  The cost is the latest cost. About 10 products are listed twice with a slightly different
  name (for example "Nestle Milk Pak 1L" and "Nestle Milk Pak 1 Ltr"), so the duplicate
  finder has work to do.
* ``sales.csv`` - one row per bill line for the last ``--days`` days (saved as UTF-8 with BOM,
  like many POS exports). Friday to Sunday are busier, the first days of the month (payday)
  are busier, and there is a small growth trend. It has popular products, products that are
  often bought together, a few refunds, and a handful of bad rows and duplicate lines on
  purpose, so the upload checks can catch them. For the Stock and Pricing apps it also has
  short promotions (lower price, more sales), about 40 products with permanent price changes
  whose demand follows a set price elasticity, and products that stopped selling (dead stock).
  The price on each line is the price on that date.
* ``stock.csv`` - stock on hand for every product in every branch on the end date. A few fast
  movers are low (less than 2 days of their recent sales); dead-stock products still have stock.
* ``cost_changes.csv`` - for each product whose cost changed, its earlier cost(s) and the date
  each one started. Some costs went up while the selling price stayed the same (margin squeeze).
* ``summary.json`` - counts and the planted facts (also printed to the screen).

The same seed always gives the same data for the same end date. Promotions, price changes and
cost changes need at least 56 days of sales; dead stock needs at least 100 days.

How to run
----------
From the repo root, with the virtual environment active::

    python tools/make_demo_data.py
    python tools/make_demo_data.py --days 120 --end-date 2026-11-30 --seed 7

Options: ``--out`` (default ``ml/data/demo``), ``--days`` (default 182),
``--end-date`` YYYY-MM-DD (default yesterday) and ``--seed`` (default 42).
"""

import argparse
import csv
import json
import math
import random
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from itertools import accumulate
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Catalog: (name, unit, cost price in PKR, basket tag). The tag links products
# that are often bought together; an empty tag means "no special pairing".
# ---------------------------------------------------------------------------
CatalogItem = tuple[str, str, float, str]

CATALOG: dict[str, list[CatalogItem]] = {
    "Dairy": [
        ("Nestle Milk Pak 1L", "pack", 255, "milk"),
        ("Nestle Milk Pak 250ml", "pack", 68, "milk"),
        ("Olpers Milk 1L", "pack", 250, "milk"),
        ("Haleeb Milk 1L", "pack", 238, "milk"),
        ("Dayfresh Full Cream Milk 1L", "pack", 232, "milk"),
        ("Nurpur Milk 1.5L", "pack", 345, "milk"),
        ("Nurpur Butter 200g", "pack", 560, "butter"),
        ("Prema Butter 100g", "pack", 290, "butter"),
        ("Blue Band Margarine 235g", "pack", 285, "butter"),
        ("Farm Fresh Eggs 12 pcs", "pack", 330, "eggs"),
        ("Desi Eggs 6 pcs", "pack", 260, "eggs"),
        ("Farm Eggs Tray 30 pcs", "pack", 790, "eggs"),
        ("Adams Cheddar Cheese 200g", "pack", 640, ""),
        ("Nurpur Cheese Slices 10 pcs", "pack", 520, ""),
        ("Adams Mozzarella 400g", "pack", 1180, ""),
        ("Nestle Dahi 400g", "pack", 165, ""),
        ("Prema Yogurt 800g", "pack", 290, ""),
        ("Olpers Cream 200ml", "pack", 255, ""),
        ("Nestle Everyday 375g", "pack", 560, ""),
        ("Tarang Tea Whitener 1L", "pack", 228, ""),
        ("Nestle Nido Fortigrow 900g", "pack", 1850, ""),
        ("Prema Lassi 250ml", "bottle", 78, ""),
        ("Olpers Chocolate Milk 180ml", "pack", 68, ""),
        ("Dayfresh Strawberry Shake 225ml", "pack", 72, ""),
        ("Adams Cream Cheese 150g", "pack", 610, ""),
    ],
    "Bakery": [
        ("Dawn Bread Large", "pcs", 175, "bread"),
        ("Dawn Bread Small", "pcs", 95, "bread"),
        ("Dawn Brown Bread", "pcs", 190, "bread"),
        ("Bake Parlor Milky Bread", "pcs", 160, "bread"),
        ("Dawn Whole Wheat Bread", "pcs", 210, "bread"),
        ("Dawn Sandwich Bread Jumbo", "pcs", 260, "bread"),
        ("Dawn Burger Buns 4 pcs", "pack", 120, ""),
        ("Dawn Hot Dog Rolls 4 pcs", "pack", 120, ""),
        ("Bake Parlor Rusk 300g", "pack", 190, ""),
        ("Gourmet Cake Rusk 200g", "pack", 230, ""),
        ("Gourmet Plain Cake 300g", "pack", 260, ""),
        ("Gourmet Fruit Cake 400g", "pack", 520, ""),
        ("Bake Parlor Pound Cake 250g", "pack", 290, ""),
        ("Gourmet Sheermal", "pcs", 70, ""),
        ("Kitchen Cuisine Baqarkhani 200g", "pack", 210, ""),
        ("Gourmet Nan Khatai 400g", "pack", 480, ""),
        ("Bake Parlor Cream Roll 6 pcs", "pack", 220, ""),
        ("Gourmet Chocolate Donut", "pcs", 95, ""),
        ("Gourmet Brownies 4 pcs", "pack", 520, ""),
        ("Bake Parlor Cupcakes 6 pcs", "pack", 300, ""),
        ("Dawn Croissant 4 pcs", "pack", 280, ""),
        ("Gourmet Pizza Base 2 pcs", "pack", 230, ""),
        ("Kitchen Cuisine Zeera Biscuit 250g", "pack", 290, ""),
        ("Gourmet Bun Kabab Buns 6 pcs", "pack", 150, ""),
    ],
    "Beverages": [
        ("Coca Cola 1.5L", "bottle", 165, "cold_drink"),
        ("Coca Cola 500ml", "bottle", 85, "cold_drink"),
        ("Pepsi 1.5L", "bottle", 160, "cold_drink"),
        ("Pepsi 345ml Can", "pcs", 90, "cold_drink"),
        ("7Up 1.5L", "bottle", 160, "cold_drink"),
        ("Sprite 1.5L", "bottle", 165, "cold_drink"),
        ("Fanta Orange 1.5L", "bottle", 160, "cold_drink"),
        ("Mountain Dew 1.5L", "bottle", 160, "cold_drink"),
        ("Mirinda 500ml", "bottle", 80, "cold_drink"),
        ("Cola Next 1.5L", "bottle", 130, "cold_drink"),
        ("Sting Energy Drink 500ml", "bottle", 105, ""),
        ("Red Bull 250ml Can", "pcs", 420, ""),
        ("Nestle Pure Life 1.5L", "bottle", 85, ""),
        ("Aquafina 500ml", "bottle", 48, ""),
        ("Aquafina Water Bottle 6L", "bottle", 190, ""),
        ("Nestle Fruita Vitals Mango 1L", "pack", 290, ""),
        ("Shezan Mango Juice 250ml", "pack", 55, ""),
        ("Tang Orange 375g", "pack", 520, ""),
        ("Rooh Afza 800ml", "bottle", 460, ""),
        ("Jam-e-Shirin 800ml", "bottle", 430, ""),
        ("Pakola Ice Cream Soda 500ml", "bottle", 80, ""),
        ("Slice Mango 1L", "pack", 260, ""),
        ("Gatorade Blue Bolt 500ml", "bottle", 150, ""),
        ("Big Apple Peach Juice 1L", "pack", 240, ""),
        ("Minute Maid Pulpy Orange 1L", "bottle", 250, ""),
    ],
    "Snacks": [
        ("Lays Masala 50g", "pack", 70, "chips"),
        ("Lays Salted 50g", "pack", 70, "chips"),
        ("Lays French Cheese 75g", "pack", 110, "chips"),
        ("Lays Yogurt & Herb 50g", "pack", 70, "chips"),
        ("Kurkure Chutney Chaska 60g", "pack", 60, "chips"),
        ("Super Crisp BBQ 40g", "pack", 45, "chips"),
        ("Pringles Original 110g", "pcs", 720, "chips"),
        ("Pringles Sour Cream & Onion 110g", "pcs", 720, "chips"),
        ("Kolson Slanty Vegetable 30g", "pack", 45, ""),
        ("Cheetos Flamin Hot 30g", "pack", 50, ""),
        ("Peek Freans Sooper 132g", "pack", 95, ""),
        ("Peek Freans Gluco 8 Pack", "pack", 110, ""),
        ("LU Prince Chocolate 77g", "pack", 70, ""),
        ("LU Tuc 96g", "pack", 75, ""),
        ("Bisconni Chocolate Chip Cookies", "pack", 140, ""),
        ("Cadbury Dairy Milk 56g", "pcs", 200, ""),
        ("Nestle KitKat 4 Finger 41g", "pcs", 150, ""),
        ("Snickers 50g", "pcs", 170, ""),
        ("Kolson Nimko Mix 250g", "pack", 180, ""),
        ("Mehran Daal Moth 200g", "pack", 160, ""),
        ("Jubilee Salted Peanuts 100g", "pack", 120, ""),
        ("Hilal Jelly Beans 50g", "pack", 45, ""),
        ("Nestle Polo Mint Roll", "pcs", 40, ""),
        ("Candyland Chocolate Eclairs Jar", "pcs", 480, ""),
    ],
    "Tea & Coffee": [
        ("Tapal Danedar 950g", "pack", 1150, "tea"),
        ("Tapal Danedar Pouch 190g", "pack", 245, "tea"),
        ("Lipton Yellow Label 475g", "pack", 760, "tea"),
        ("Tapal Family Mixture 475g", "pack", 610, "tea"),
        ("Brooke Bond Supreme 430g", "pack", 640, "tea"),
        ("Vital Premium Tea 900g", "pack", 1080, "tea"),
        ("Tapal Mezban 900g", "pack", 1050, "tea"),
        ("Tapal Tezdum 430g", "pack", 560, "tea"),
        ("Brooke Bond A1 Mixture 475g", "pack", 600, "tea"),
        ("Loose Kenya Tea (per kg)", "kg", 1100, "tea"),
        ("Lipton Yellow Label Tea Bags 100 pcs", "pack", 830, ""),
        ("Supreme Tea Bags 50 pcs", "pack", 420, ""),
        ("Tapal Green Tea Jasmine 30 Bags", "pack", 220, ""),
        ("Lipton Green Tea 25 Bags", "pack", 250, ""),
        ("Tapal Elaichi Chai 30 Bags", "pack", 230, ""),
        ("Twinings English Breakfast 25 Bags", "pack", 980, ""),
        ("Nescafe Classic 100g", "jar", 1250, ""),
        ("Nescafe Gold 95g", "jar", 2350, ""),
        ("Nescafe 3in1 Sachets 10 pcs", "pack", 330, ""),
        ("Nescafe Cappuccino 8 Sachets", "pack", 560, ""),
        ("Davidoff Rich Aroma 100g", "jar", 2600, ""),
        ("Coffee Mate Creamer 400g", "jar", 1150, ""),
        ("Ahmed Kashmiri Chai Mix 200g", "pack", 450, ""),
    ],
    "Rice, Flour & Sugar": [
        ("Guard Basmati Rice 5kg", "pack", 1750, "rice"),
        ("Falak Sella Rice 5kg", "pack", 1600, "rice"),
        ("Kernel Super Basmati 1kg", "pack", 380, "rice"),
        ("Guard Brown Rice 1kg", "pack", 520, "rice"),
        ("Loose Basmati Rice (per kg)", "kg", 320, "rice"),
        ("Loose Sella Chawal (per kg)", "kg", 290, "rice"),
        ("Sunridge Chakki Atta 10kg", "pack", 1350, ""),
        ("Ashrafi Chakki Atta 5kg", "pack", 700, ""),
        ("Sunridge Fortified Atta 5kg", "pack", 720, ""),
        ("Fauji Maida 1kg", "pack", 140, ""),
        ("Sunridge Suji 1kg", "pack", 160, ""),
        ("National Besan 500g", "pack", 190, ""),
        ("Loose Sugar (per kg)", "kg", 145, "sugar"),
        ("Shakarganj Sugar 1kg", "pack", 160, "sugar"),
        ("Shakarganj Brown Sugar 1kg", "pack", 230, "sugar"),
        ("Loose Daal Chana (per kg)", "kg", 280, ""),
        ("Falak Masoor Daal 1kg", "pack", 330, ""),
        ("Mitchells Moong Dal 500g", "pack", 190, ""),
        ("Kolson Spaghetti 500g", "pack", 180, ""),
        ("Bake Parlor Macaroni 400g", "pack", 160, ""),
        ("Quaker Oats 400g", "pack", 520, ""),
        ("Kelloggs Corn Flakes 500g", "pack", 950, ""),
        ("Rafhan Corn Flour 300g", "pack", 150, ""),
        ("Kolson Vermicelli 150g", "pack", 75, ""),
    ],
    "Cooking Oil & Ghee": [
        ("Dalda Cooking Oil 5L", "tin", 2950, "oil"),
        ("Dalda Banaspati Ghee 1kg", "pack", 590, "oil"),
        ("Habib Cooking Oil 1L Pouch", "pack", 560, "oil"),
        ("Habib Ghee 5kg Tin", "tin", 2700, "oil"),
        ("Sufi Canola Oil 3L", "bottle", 1850, "oil"),
        ("Eva Sunflower Oil 1L", "bottle", 640, "oil"),
        ("Seasons Canola Oil 5L", "bottle", 3150, "oil"),
        ("Meezan Ghee 1kg", "pack", 560, "oil"),
        ("Kisan Cooking Oil 1L", "bottle", 570, "oil"),
        ("Soya Supreme Oil 1L", "bottle", 600, "oil"),
        ("Tullo Banaspati 2.5kg", "tin", 1450, "oil"),
        ("Canolive Oil 3L", "bottle", 1950, "oil"),
        ("Sasso Olive Oil 500ml", "bottle", 1450, ""),
        ("Borges Olive Oil 250ml", "bottle", 950, ""),
        ("Nurpur Desi Ghee 1kg", "tin", 2450, ""),
        ("Haleeb Desi Ghee 500g", "pack", 1250, ""),
        ("Kisan Mustard Oil 1L", "bottle", 620, ""),
        ("Mezan Corn Oil 1L", "bottle", 680, ""),
        ("Shan Coconut Cooking Oil 500ml", "bottle", 890, ""),
        ("Zaiqa Banaspati 1kg", "pack", 540, ""),
        ("Latif Cooking Oil 3L Bottle", "bottle", 1700, ""),
        ("Fauji Cooking Oil 1L", "pack", 565, ""),
        ("Dalda Fortified Canola 3L", "bottle", 1900, ""),
        ("Eva Ghee Pouch 500g", "pack", 290, ""),
    ],
    "Spices": [
        ("Shan Biryani Masala 50g", "pack", 120, "spice"),
        ("Shan Bombay Biryani 65g", "pack", 150, "spice"),
        ("Shan Qorma Masala 50g", "pack", 115, "spice"),
        ("Shan Nihari Masala 60g", "pack", 125, "spice"),
        ("National Chicken Tikka 50g", "pack", 110, "spice"),
        ("National Red Chilli Powder 200g", "pack", 330, "spice"),
        ("National Haldi Powder 200g", "pack", 230, "spice"),
        ("Shan Garam Masala 50g", "pack", 150, "spice"),
        ("Mehran Dhania Powder 200g", "pack", 210, "spice"),
        ("Loose Zeera (per kg)", "kg", 1600, "spice"),
        ("National Iodized Salt 800g", "pack", 60, ""),
        ("Himalayan Pink Salt 800g", "pack", 120, ""),
        ("Shan Kheer Mix 150g", "pack", 220, ""),
        ("National Custard Vanilla 300g", "pack", 290, ""),
        ("National Ketchup 800g", "bottle", 420, ""),
        ("Shangrila Chilli Garlic Sauce 800g", "bottle", 450, ""),
        ("Mitchells Mango Pickle 1kg", "jar", 680, ""),
        ("Shan Achar Gosht 50g", "pack", 120, ""),
        ("Mehran Black Pepper 50g", "pack", 280, ""),
        ("Knorr Chicken Cubes 6 pcs", "pack", 130, ""),
        ("Shan Haleem Mix 300g", "pack", 320, ""),
        ("National Lahori Chargha 50g", "pack", 110, ""),
        ("Mehran Ginger Garlic Paste 320g", "jar", 260, ""),
        ("Young's Vinegar 800ml", "bottle", 120, ""),
        ("Loose Laal Mirch Sabut (per kg)", "kg", 1400, ""),
    ],
    "Personal Care": [
        ("Safeguard Soap White 135g", "pcs", 180, ""),
        ("Lux Rose Soap 120g", "pcs", 150, ""),
        ("Lifebuoy Total 115g", "pcs", 125, ""),
        ("Dettol Original Soap 110g", "pcs", 170, ""),
        ("Head & Shoulders Shampoo 360ml", "bottle", 1150, ""),
        ("Sunsilk Black Shine 360ml", "bottle", 850, ""),
        ("Pantene Hair Fall Control 360ml", "bottle", 1100, ""),
        ("Clear Men Anti Dandruff 175ml", "bottle", 620, ""),
        ("Colgate Toothpaste 150g", "pcs", 320, ""),
        ("Sensodyne Repair 100g", "pcs", 680, ""),
        ("Close Up Red Hot 120g", "pcs", 260, ""),
        ("Oral-B Toothbrush Medium", "pcs", 160, ""),
        ("Gillette Blue II Razor 5 pcs", "pack", 380, ""),
        ("Nivea Body Lotion 400ml", "bottle", 1450, ""),
        ("Vaseline Petroleum Jelly 100ml", "jar", 330, ""),
        ("Glow & Lovely Cream 50g", "pcs", 290, ""),
        ("Parachute Coconut Oil 200ml", "bottle", 380, ""),
        ("Dettol Hand Wash 200ml", "bottle", 320, ""),
        ("Always Ultra Thin Large 8 pcs", "pack", 330, ""),
        ("Rexona Men Deodorant 150ml", "pcs", 780, ""),
        ("Dabur Amla Hair Oil 200ml", "bottle", 420, ""),
        ("Nivea Men Face Wash 100ml", "pcs", 780, ""),
        ("Palmolive Shower Gel 250ml", "bottle", 650, ""),
        ("Stayfree Secure Nights 7 pcs", "pack", 310, ""),
    ],
    "Household Cleaning": [
        ("Surf Excel 1kg", "pack", 590, ""),
        ("Ariel Washing Powder 1kg", "pack", 640, ""),
        ("Bonus Tristar 1kg", "pack", 360, ""),
        ("Brite Maximum Power 1kg", "pack", 520, ""),
        ("Express Power Detergent 900g", "pack", 330, ""),
        ("Vim Dishwash Bar 300g", "pcs", 110, ""),
        ("Lemon Max Bar 260g", "pcs", 95, ""),
        ("Lemon Max Liquid 475ml", "bottle", 280, ""),
        ("Harpic Toilet Cleaner 500ml", "bottle", 430, ""),
        ("Dettol Antiseptic Liquid 250ml", "bottle", 520, ""),
        ("Dettol Surface Cleaner 500ml", "bottle", 590, ""),
        ("Mortein Insect Spray 375ml", "pcs", 620, ""),
        ("Colin Glass Cleaner 500ml", "bottle", 420, ""),
        ("Rose Petal Tissue Box 100 pcs", "pcs", 170, ""),
        ("Rose Petal Kitchen Towel 2 Rolls", "pack", 330, ""),
        ("Scotch-Brite Scrub Pad 3 pcs", "pack", 210, ""),
        ("Comfort Fabric Softener 1L", "bottle", 680, ""),
        ("Robin Liquid Blue 150ml", "bottle", 110, ""),
        ("Max All Purpose Cleaner 500ml", "bottle", 380, ""),
        ("Mr Muscle Kitchen 500ml", "bottle", 750, ""),
        ("Odonil Air Freshener 50g", "pcs", 150, ""),
        ("Air Wick Spray 300ml", "pcs", 750, ""),
        ("Finis Phenyle 2.5L", "bottle", 520, ""),
        ("Fiesta Garbage Bags 30 pcs", "pack", 260, ""),
    ],
    "Frozen Food": [
        ("K&N's Chicken Nuggets 1kg", "pack", 1650, ""),
        ("K&N's Seekh Kabab 18 pcs", "pack", 1150, ""),
        ("K&N's Burger Patties 12 pcs", "pack", 1250, ""),
        ("K&N's Hot Wings 1kg", "pack", 1600, ""),
        ("Sabroso Nuggets 1kg", "pack", 1450, ""),
        ("Sabroso French Fries 1kg", "pack", 560, ""),
        ("Sabroso Green Peas 500g", "pack", 280, ""),
        ("Dawn Paratha 5 pcs", "pack", 260, ""),
        ("Dawn Paratha Family Pack 20 pcs", "pack", 900, ""),
        ("Dawn Aloo Paratha 4 pcs", "pack", 300, ""),
        ("Menu Chapli Kabab 12 pcs", "pack", 980, ""),
        ("Menu Chicken Lollipops 500g", "pack", 820, ""),
        ("Mon Salwa Spring Rolls 12 pcs", "pack", 520, ""),
        ("Mon Salwa Aloo Samosa 24 pcs", "pack", 650, ""),
        ("Mon Salwa Shami Kabab 12 pcs", "pack", 780, ""),
        ("Igloo Vanilla Ice Cream 1.5L", "pack", 650, ""),
        ("Omore Chocolate Fudge 1.4L", "pack", 680, ""),
        ("Walls Cornetto Chocolate", "pcs", 150, ""),
        ("Walls Feast", "pcs", 90, ""),
        ("Walls Kulfa", "pcs", 70, ""),
        ("Igloo Mango Tub 500ml", "pack", 320, ""),
        ("K&N's Chicken Sausages 340g", "pack", 620, ""),
        ("Sabroso Chicken Samosa 12 pcs", "pack", 590, ""),
        ("Dawn Frozen Chapati 10 pcs", "pack", 280, ""),
    ],
    "Baby Care": [
        ("Pampers Baby Dry Medium 60 pcs", "pack", 2950, ""),
        ("Pampers Premium Care Small 46 pcs", "pack", 3400, ""),
        ("Molfix Diapers Large 40 pcs", "pack", 2400, ""),
        ("Canbebe Diapers Medium 64 pcs", "pack", 2700, ""),
        ("Huggies Wonder Pants XL 38 pcs", "pack", 3100, ""),
        ("Johnson's Baby Shampoo 200ml", "bottle", 720, ""),
        ("Johnson's Baby Powder 200g", "pcs", 550, ""),
        ("Johnson's Lotion 100ml", "bottle", 520, ""),
        ("Pigeon Feeding Bottle 240ml", "pcs", 1100, ""),
        ("Nestle Cerelac Wheat 175g", "pack", 560, ""),
        ("Cerelac Mixed Fruit 350g", "pack", 980, ""),
        ("Nestle Nan Pro 1 400g", "tin", 3300, ""),
        ("Nestle Lactogen 1 400g", "tin", 2300, ""),
        ("Similac Total Comfort 360g", "tin", 3450, ""),
        ("Bonnisan Gripe Water 120ml", "bottle", 180, ""),
        ("Pampers Baby Wipes 64 pcs", "pack", 520, ""),
        ("Cool & Cool Wet Tissues 72 pcs", "pack", 380, ""),
        ("Farlin Silicone Nipple 2 pcs", "pack", 280, ""),
        ("Sudocrem 125g", "jar", 1450, ""),
        ("Chicco Baby Moments Bath 200ml", "bottle", 1300, ""),
        ("Mothercare All We Know Oil 300ml", "bottle", 1650, ""),
        ("Farex Rice Cereal 300g", "pack", 870, ""),
        ("Pigeon Baby Cotton Buds 100 pcs", "pack", 240, ""),
        ("Bebe Baby Soap 75g", "pcs", 120, ""),
    ],
}

# The same real product entered twice with a slightly different name (same category).
NAME_VARIANTS: list[tuple[str, str]] = [
    ("Nestle Milk Pak 1L", "Nestle Milk Pak 1 Ltr"),
    ("Lays Masala 50g", "Lay's Masala 50g"),
    ("Tapal Danedar 950g", "Tapal Danedar 950 g"),
    ("Dalda Cooking Oil 5L", "DALDA Cooking Oil 5 L"),
    ("Coca Cola 1.5L", "Coca-Cola 1.5L"),
    ("Shan Biryani Masala 50g", "Shan Biryani Masala 50 g"),
    ("Surf Excel 1kg", "Surf-Excel 1Kg"),
    ("Dawn Bread Large", "Dawn Large Bread"),
    ("Olpers Milk 1L", "Olper's Milk 1L"),
    ("Safeguard Soap White 135g", "Safeguard White Soap 135g"),
]

PAIRED_NAMES = {name for pair in NAME_VARIANTS for name in pair}

# Everyday items that sell far more than the rest.
BEST_SELLERS: list[str] = [
    "Olpers Milk 1L",
    "Nestle Milk Pak 1L",
    "Dawn Bread Large",
    "Farm Fresh Eggs 12 pcs",
    "Tapal Danedar 950g",
    "Loose Sugar (per kg)",
    "Coca Cola 1.5L",
    "Pepsi 1.5L",
    "Lays Masala 50g",
    "Dalda Cooking Oil 5L",
    "Loose Basmati Rice (per kg)",
    "Shan Biryani Masala 50g",
    "Surf Excel 1kg",
    "Safeguard Soap White 135g",
]
BEST_SELLER_WEIGHT = 0.2

# Groups of tags that shoppers often buy together.
BASKETS: list[tuple[tuple[str, ...], int]] = [
    (("bread", "eggs", "butter"), 3),
    (("tea", "milk", "sugar"), 3),
    (("chips", "cold_drink"), 3),
    (("rice", "oil", "spice"), 2),
]

BRANCHES: dict[str, int] = {"BR01": 96, "BR02": 84, "BR03": 72}  # base bills per day
WEEKDAY_FACTORS = [0.92, 0.90, 0.93, 0.97, 1.12, 1.20, 1.16]  # Monday to Sunday
TREND = 0.08  # bills grow by about 8% from the first to the last day
LINES_PER_BILL = [1, 2, 3, 4, 5, 6]
LINES_CUM = list(accumulate([12, 20, 22, 20, 14, 12]))
UNIT_QTYS = [1, 2, 3, 4, 5, 6]
UNIT_QTY_CUM = list(accumulate([70, 20, 7, 1.5, 1, 0.5]))
OPEN_HOURS = list(range(9, 23))  # last bill starts before 23:00
HOUR_WEIGHTS = [3, 4, 5, 6, 6, 5, 5, 6, 8, 10, 11, 10, 8, 5]
WEIGHED_QTYS = [0.5, 1, 1, 1.25, 1.5, 2, 2.5, 5]
REFUND_RATE = 0.005
BAD_ROW_KINDS = [
    "impossible_date",
    "negative_price",
    "unknown_branch",
    "future_date",
    "zero_qty",
    "empty_bill_no",
]
BASKET_RATE = 0.4

# Planted facts for the Stock and Pricing apps.
EVENT_MIN_DAYS = 56  # promotions, price changes and cost changes need this many days
DEAD_MIN_DAYS = 100  # dead stock needs this many days
PRICE_CHANGE_PRODUCTS = 40
STEADY_RATE = (0.018, 0.03)  # price-change products: share of bills that hold one
STEADY_QTYS = [1, 2, 3]
STEADY_QTY_WEIGHTS = [80, 17, 3]
SQUEEZE_PRODUCTS = 9  # cost up, selling price unchanged
COST_FOLLOW_PRODUCTS = 11  # cost moved, the price followed later
DEAD_STOCK_PRODUCTS = 18
DEAD_MIN_GAP = 62  # days without any sale at the end of the period
LOW_STOCK_ROWS = 20
RECENT_DAYS = 28  # window for "recent average sales"

PRODUCT_HEADER = ["SKU", "Product Name", "Category", "Unit", "Cost Price"]
SALES_HEADER = [
    "Branch",
    "Bill No",
    "Date",
    "SKU",
    "Item Desc",
    "Qty",
    "Price",
    "Discount",
    "Refund",
]
STOCK_HEADER = ["Branch Code", "SKU", "Product", "Qty On Hand", "As Of"]
COST_HEADER = ["SKU", "Product Name", "Category", "Unit", "Cost Price", "Valid From"]


@dataclass
class Product:
    sku: str
    name: str
    category: str
    unit: str
    cost: float  # latest cost
    tag: str
    weight: float = 1.0
    price: float = 0.0  # selling price on the first day
    price_steps: list[tuple[date, float]] = field(default_factory=list)  # permanent changes
    elasticity: float | None = None
    promos: list[tuple[date, date, float, float]] = field(default_factory=list)
    cost_history: list[tuple[date, float]] = field(default_factory=list)  # (valid from, cost)
    stop_day: date | None = None  # dead stock: no sales from this day on
    bill_rate: float = 0.0  # > 0: sold at a steady rate per bill (price-change products)

    @property
    def weighed(self) -> bool:
        return self.unit == "kg"


@dataclass
class Promotion:
    number: int
    start: date
    end: date
    products: list[Product]


@dataclass
class SaleRow:
    when: datetime
    kind: str  # "ok", "refund" or a bad-row type
    values: list[str]


@dataclass
class SalesStats:
    total: dict[tuple[str, str], float] = field(default_factory=dict)  # units per branch/SKU
    recent: dict[tuple[str, str], float] = field(default_factory=dict)  # last RECENT_DAYS days
    last_sale: dict[str, date] = field(default_factory=dict)


class Picker:
    """Weighted random choice that is fast for many draws."""

    def __init__(self, items: list[Product], weights: list[float]) -> None:
        self.items = items
        self.cum = list(accumulate(weights))

    def pick(self, rng: random.Random) -> Product:
        return rng.choices(self.items, cum_weights=self.cum, k=1)[0]


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------
def build_products(rng: random.Random) -> list[Product]:
    """Create the product list: catalog items first, then the name variants."""
    products: list[Product] = []
    for category, items in CATALOG.items():
        for name, unit, cost, tag in items:
            sku = f"SKU-{len(products) + 1:05d}"
            products.append(Product(sku, name, category, unit, float(cost), tag))

    by_name = {p.name: p for p in products}
    for original_name, variant_name in NAME_VARIANTS:
        original = by_name[original_name]
        sku = f"SKU-{len(products) + 1:05d}"
        variant = Product(
            sku, variant_name, original.category, original.unit, original.cost, original.tag
        )
        products.append(variant)

    set_popularity(products, rng)
    return products


def set_popularity(products: list[Product], rng: random.Random) -> None:
    """Give a long-tail popularity: a few best sellers, many slow movers."""
    ranks = list(range(len(products)))
    rng.shuffle(ranks)
    for product, rank in zip(products, ranks, strict=True):
        product.weight = 1.0 / (rank + 10)
        if product.tag:
            product.weight *= 2.0

    by_name = {p.name: p for p in products}
    for name in BEST_SELLERS:
        by_name[name].weight = BEST_SELLER_WEIGHT
    for original_name, variant_name in NAME_VARIANTS:
        by_name[variant_name].weight = by_name[original_name].weight * 0.25


def set_prices(products: list[Product], rng: random.Random) -> None:
    """Starting selling price = cost * 1.15-1.35."""
    for product in products:
        product.price = round(product.cost * rng.uniform(1.15, 1.35), 2)


def by_popularity(products: list[Product]) -> list[Product]:
    return sorted(products, key=lambda p: -p.weight)


def spread_days(days: int, count: int, rng: random.Random, margin: int = 10) -> list[int]:
    """`count` day offsets spread over the period, one in each equal slice."""
    width = (days - 2 * margin) / count
    return [margin + int(width * (k + rng.uniform(0.15, 0.85))) for k in range(count)]


def plan_price_changes(
    products: list[Product], start: date, days: int, rng: random.Random
) -> list[Product]:
    """About 40 products get 3-5 permanent price changes and a price elasticity.

    Half are elastic (-1.5 to -2.5), half inelastic (-0.3 to -0.8). Prices move up and down
    around the start price (not one way), so the growth trend does not blur the price effect.
    These products are put into bills at a steady rate (see add_steady_lines), so the price
    effect is not lost in random noise. Only untagged products sold by the piece are used.
    """
    pool = [
        p
        for p in by_popularity(products)
        if not p.tag and not p.weighed and p.name not in PAIRED_NAMES
    ]
    chosen = rng.sample(pool[:90], PRICE_CHANGE_PRODUCTS)
    for index, product in enumerate(chosen):
        product.bill_rate = rng.uniform(*STEADY_RATE)
        if index % 2 == 0:
            product.elasticity = round(rng.uniform(-2.5, -1.5), 2)
        else:
            product.elasticity = round(rng.uniform(-0.8, -0.3), 2)
        price = product.price
        for offset in spread_days(days, rng.randint(3, 5), rng):
            step = rng.uniform(0.06, 0.15)
            sign = rng.choice((1, -1))
            if price != product.price:
                sign = -1 if price > product.price else 1  # move back towards the start price
            if sign < 0 and price * (1 - step) < product.cost * 1.12:
                sign = 1  # keep a margin over cost
            price = round(price * (1 + sign * step), 2)
            product.price_steps.append((start + timedelta(days=offset), price))
    return chosen


def plan_promotions(
    products: list[Product], start: date, days: int, rng: random.Random
) -> list[Promotion]:
    """4-6 short promotions (5-10 days): a few products 10-25% cheaper and selling more."""
    pool = [
        p
        for p in by_popularity(products)
        if p.elasticity is None and p.name not in PAIRED_NAMES and p.name not in BEST_SELLERS
    ][:50]
    count = rng.randint(4, 6)
    width = (days - 14) / count
    promotions: list[Promotion] = []
    for k in range(count):
        length = rng.randint(5, 10)
        first_offset = 7 + int(width * k)
        last_offset = 7 + int(width * (k + 1)) - length - 1
        offset = rng.randint(first_offset, max(first_offset, last_offset))
        first = start + timedelta(days=offset)
        last = first + timedelta(days=length - 1)
        items = rng.sample([p for p in pool if not p.promos], rng.randint(3, 5))
        for product in items:
            discount = rng.uniform(0.10, 0.25)
            uplift = round(1 + discount * rng.uniform(7, 10), 2)  # deeper cut, bigger lift
            promo_price = round(product.price * (1 - discount), 2)
            product.promos.append((first, last, promo_price, uplift))
        promotions.append(Promotion(k + 1, first, last, sorted(items, key=lambda p: p.sku)))
    return promotions


def plan_cost_changes(
    products: list[Product],
    price_changed: list[Product],
    start: date,
    days: int,
    rng: random.Random,
) -> list[Product]:
    """About 20 products get a new cost. Products.csv keeps only the latest cost.

    * Margin squeeze: the cost went up (some twice) but the selling price never changed.
    * The rest are price-change products: the cost moved a few days before the first price
      change, in the same direction.
    """
    pool = [
        p
        for p in by_popularity(products)
        if p.elasticity is None and not p.promos and p.name not in PAIRED_NAMES
    ][:150]
    changed: list[Product] = []
    for index, product in enumerate(rng.sample(pool, SQUEEZE_PRODUCTS)):
        cost = product.cost
        history = [(start, cost)]
        steps = 2 if index < 3 else 1
        for number, offset in enumerate(spread_days(days, steps, rng, margin=days // 5)):
            rise = rng.uniform(1.06, 1.12) if number == 0 else rng.uniform(1.03, 1.06)
            cost = round(min(cost * rise, product.price * 0.97), 2)
            history.append((start + timedelta(days=offset), cost))
        product.cost_history = history
        product.cost = cost
        changed.append(product)

    for product in rng.sample(price_changed, COST_FOLLOW_PRODUCTS):
        first_day, first_price = product.price_steps[0]
        direction = 1 if first_price > product.price else -1
        when = max(start + timedelta(days=1), first_day - timedelta(days=rng.randint(3, 10)))
        cost = round(product.cost * (1 + direction * rng.uniform(0.03, 0.08)), 2)
        product.cost_history = [(start, product.cost), (when, cost)]
        product.cost = cost
        changed.append(product)
    return sorted(changed, key=lambda p: p.sku)


def plan_dead_stock(
    products: list[Product], end: date, days: int, rng: random.Random
) -> list[Product]:
    """Products that sold early in the period, then stopped for 62+ days (dead stock)."""
    pool = [
        p
        for p in by_popularity(products)
        if not p.tag
        and p.elasticity is None
        and not p.promos
        and not p.cost_history
        and p.name not in PAIRED_NAMES
        and p.name not in BEST_SELLERS
    ]
    chosen = rng.sample(pool[20:120], DEAD_STOCK_PRODUCTS)
    for product in chosen:
        gap = rng.randint(DEAD_MIN_GAP, min(110, days - 30))
        product.stop_day = end - timedelta(days=gap - 1)
    return sorted(chosen, key=lambda p: p.sku)


# ---------------------------------------------------------------------------
# Prices and demand on a given day
# ---------------------------------------------------------------------------
def regular_price(product: Product, day: date) -> float:
    price = product.price
    for when, value in product.price_steps:
        if day < when:
            break
        price = value
    return price


def promo_on(product: Product, day: date) -> tuple[date, date, float, float] | None:
    for promo in product.promos:
        if promo[0] <= day <= promo[1]:
            return promo
    return None


def price_on(product: Product, day: date) -> float:
    promo = promo_on(product, day)
    return promo[2] if promo else regular_price(product, day)


def demand_factor(product: Product, day: date) -> float:
    """How much more (or less) a product sells on a day than usual."""
    if product.stop_day is not None and day >= product.stop_day:
        return 0.0
    promo = promo_on(product, day)
    if promo:
        return promo[3]
    if product.elasticity is not None:
        return (regular_price(product, day) / product.price) ** product.elasticity
    return 1.0


def day_pickers(
    products: list[Product], tags: list[str], day: date
) -> tuple[Picker, dict[str, Picker]]:
    """Product pickers for one day, with promotions and dead stock applied.

    Steady-rate products are left out; add_steady_lines puts them into the bills.
    """
    live = [(p, p.weight * demand_factor(p, day)) for p in products if not p.bill_rate]
    live = [(p, w) for p, w in live if w > 0]
    picker = Picker([p for p, _ in live], [w for _, w in live])
    tag_pickers: dict[str, Picker] = {}
    for tag in tags:
        pairs = [(p, w) for p, w in live if p.tag == tag]
        tag_pickers[tag] = Picker([p for p, _ in pairs], [w for _, w in pairs])
    return picker, tag_pickers


# ---------------------------------------------------------------------------
# Sales
# ---------------------------------------------------------------------------
def payday_factor(day: date) -> float:
    """Busier in the first days of the month (payday), a bit quieter at the end."""
    if day.day <= 5:
        return 1.20 - 0.03 * (day.day - 1)
    if day.day <= 10:
        return 1.04
    if day.day >= 25:
        return 0.92
    return 0.98


def bills_for_day(base: int, day: date, day_index: int, days: int, rng: random.Random) -> int:
    """Number of bills for one branch on one day (weekday, payday, small growth)."""
    trend = 1.0 + TREND * day_index / max(days - 1, 1)
    factor = WEEKDAY_FACTORS[day.weekday()] * payday_factor(day) * trend
    return max(1, round(base * factor * rng.uniform(0.95, 1.05)))


def bill_times(day: date, count: int, rng: random.Random) -> list[datetime]:
    """Random sorted bill times during shop hours."""
    hours = rng.choices(OPEN_HOURS, weights=HOUR_WEIGHTS, k=count)
    start = datetime(day.year, day.month, day.day)
    times = [start + timedelta(hours=h, minutes=rng.randrange(60)) for h in hours]
    return sorted(times)


def choose_bill_products(
    rng: random.Random, picker: Picker, tag_pickers: dict[str, Picker]
) -> tuple[list[Product], int]:
    """Pick the products of one bill, sometimes starting with a 'bought together' basket.

    Returns the products and how many of them (at the start) came from the basket.
    """
    size = rng.choices(LINES_PER_BILL, cum_weights=LINES_CUM, k=1)[0]
    chosen: list[Product] = []
    if size >= 2 and rng.random() < BASKET_RATE:
        tags = rng.choices([b[0] for b in BASKETS], weights=[b[1] for b in BASKETS], k=1)[0]
        for position, tag in enumerate(tags):
            if position >= 2 and rng.random() > 0.7:
                continue
            chosen.append(tag_pickers[tag].pick(rng))
        chosen = chosen[:size]

    basket = len(chosen)
    seen = {p.sku for p in chosen}
    while len(chosen) < size:
        product = picker.pick(rng)
        if product.sku not in seen:
            seen.add(product.sku)
            chosen.append(product)
    return chosen, basket


def add_steady_lines(
    bills: list[tuple[list[Product], int]],
    steady: list[Product],
    day: date,
    rng: random.Random,
) -> None:
    """Put the steady-rate products into a branch's bills for one day.

    Each one takes the place of a random non-basket line, so the number of lines does not
    change. The expected number of lines follows the number of bills (weekday, payday, trend)
    and the product's price elasticity, with little random noise.
    """
    for product in steady:
        expected = product.bill_rate * len(bills) * demand_factor(product, day)
        lines = int(expected) + (1 if rng.random() < expected % 1 else 0)
        open_bills = [b for b in bills if any(not p.bill_rate for p in b[0][b[1] :])]
        for items, basket in rng.sample(open_bills, min(lines, len(open_bills))):
            free = [i for i in range(basket, len(items)) if not items[i].bill_rate]
            items[rng.choice(free)] = product


def pick_qty(product: Product, rng: random.Random) -> float:
    if product.bill_rate:  # steady sellers: mostly one at a time, keeps the price effect clear
        return rng.choices(STEADY_QTYS, weights=STEADY_QTY_WEIGHTS, k=1)[0]
    if product.weighed:
        return rng.choice(WEIGHED_QTYS)
    return rng.choices(UNIT_QTYS, cum_weights=UNIT_QTY_CUM, k=1)[0]


def pick_discount(line_total: float, rng: random.Random) -> str:
    roll = rng.random()
    if roll < 0.85:
        return ""
    if roll < 0.92:
        return "0"
    amount = max(5, round(line_total * rng.uniform(0.03, 0.10) / 5) * 5)
    return f"{min(amount, line_total * 0.5):.2f}"


def fmt_qty(qty: float) -> str:
    return str(int(qty)) if qty == int(qty) else f"{qty:g}"


def fmt_price(price: float, rng: random.Random) -> str:
    if price >= 1000 and rng.random() < 0.3:
        return f"{price:,.2f}"
    return f"{price:.2f}"


def fmt_when(when: datetime) -> str:
    return f"{when.day:02d}/{when.month:02d}/{when.year} {when.hour:02d}:{when.minute:02d}"


def fmt_day(day: date) -> str:
    return f"{day.day:02d}/{day.month:02d}/{day.year}"


def make_bill_rows(
    branch: str,
    bill_no: str,
    when: datetime,
    products: list[Product],
    rng: random.Random,
) -> list[SaleRow]:
    refund = rng.random() < REFUND_RATE
    date_text = fmt_when(when)
    rows: list[SaleRow] = []
    for product in products:
        qty = pick_qty(product, rng)
        price = price_on(product, when.date())
        discount = "" if refund else pick_discount(qty * price, rng)
        if refund:
            qty = -qty
        values = [
            branch,
            bill_no,
            date_text,
            product.sku,
            product.name,
            fmt_qty(qty),
            fmt_price(price, rng),
            discount,
            "Yes" if refund else "",
        ]
        rows.append(SaleRow(when, "refund" if refund else "ok", values))
    return rows


def generate_sales(
    products: list[Product], start: date, days: int, rng: random.Random
) -> tuple[list[SaleRow], SalesStats]:
    """Make all normal bills. Returns rows sorted by time and units sold per branch/SKU."""
    tags = sorted({p.tag for p in products if p.tag})
    steady = [p for p in products if p.bill_rate]
    counters = dict.fromkeys(BRANCHES, 0)
    stats = SalesStats()
    recent_from = days - RECENT_DAYS
    rows: list[SaleRow] = []

    for day_index in range(days):
        day = start + timedelta(days=day_index)
        picker, tag_pickers = day_pickers(products, tags, day)
        day_rows: list[SaleRow] = []
        for branch, base in BRANCHES.items():
            count = bills_for_day(base, day, day_index, days, rng)
            bills = [choose_bill_products(rng, picker, tag_pickers) for _ in range(count)]
            add_steady_lines(bills, steady, day, rng)
            for when, (items, _) in zip(bill_times(day, count, rng), bills, strict=True):
                counters[branch] += 1
                bill_no = f"{branch}-{counters[branch]:06d}"
                bill_rows = make_bill_rows(branch, bill_no, when, items, rng)
                for product, row in zip(items, bill_rows, strict=True):
                    key = (branch, product.sku)
                    units = float(row.values[5])
                    stats.total[key] = stats.total.get(key, 0.0) + abs(units)
                    if row.kind == "ok":
                        stats.last_sale[product.sku] = day
                        if day_index >= recent_from:
                            stats.recent[key] = stats.recent.get(key, 0.0) + units
                day_rows.extend(bill_rows)
        day_rows.sort(key=lambda r: r.when)
        rows.extend(day_rows)
    return rows, stats


def make_bad_rows(
    products: list[Product], start: date, end: date, days: int, rng: random.Random
) -> list[SaleRow]:
    """Rows that an upload check should reject. Each one is its own bill."""
    plan = [
        ("impossible_date", "BR01"),
        ("impossible_date", "BR02"),
        ("impossible_date", "BR03"),
        ("negative_price", "BR01"),
        ("negative_price", "BR02"),
        ("unknown_branch", "BR99"),
        ("unknown_branch", "BR99"),
        ("future_date", "BR01"),
        ("zero_qty", "BR03"),
        ("empty_bill_no", "BR02"),
    ]
    impossible = [f"32/13/{end.year} 10:00", f"31/02/{end.year} 14:30", f"00/05/{end.year} 18:45"]
    rows: list[SaleRow] = []
    for number, (kind, branch) in enumerate(plan, start=1):
        product = rng.choice(products)
        day = start + timedelta(days=rng.randrange(days))
        when = datetime(day.year, day.month, day.day, rng.choice(OPEN_HOURS), rng.randrange(60))
        date_text = fmt_when(when)
        if kind == "impossible_date":
            date_text = impossible.pop(0)
        elif kind == "future_date":
            when = datetime.combine(end + timedelta(days=30), when.time())
            date_text = fmt_when(when)
        price = price_on(product, day)
        if kind == "negative_price":
            price = -price
        values = [
            branch,
            "" if kind == "empty_bill_no" else f"{branch}-BAD-{number:03d}",
            date_text,
            product.sku,
            product.name,
            "0" if kind == "zero_qty" else "1",
            f"{price:.2f}",
            "",
            "",
        ]
        rows.append(SaleRow(when, kind, values))
    return rows


def add_duplicates(rows: list[SaleRow], count: int, rng: random.Random) -> list[SaleRow]:
    """Copy a few normal lines and put each copy right after its original."""
    normal = [i for i, r in enumerate(rows) if r.kind == "ok"]
    picks = set(rng.sample(normal, count))
    result: list[SaleRow] = []
    for index, row in enumerate(rows):
        result.append(row)
        if index in picks:
            result.append(SaleRow(row.when, "duplicate", list(row.values)))
    return result


# ---------------------------------------------------------------------------
# Stock
# ---------------------------------------------------------------------------
def build_stock(
    products: list[Product],
    stats: SalesStats,
    days: int,
    end: date,
    rng: random.Random,
) -> tuple[list[list[str]], list[dict[str, Any]]]:
    """Stock on hand: 6-30 days of cover, a few fast movers low, dead stock still on shelf.

    Returns the CSV rows and the low rows (less than 2 days of recent average sales).
    """
    window = min(RECENT_DAYS, days)
    movers = [
        (stats.recent.get((b, p.sku), 0.0) / window, b, p)
        for b in BRANCHES
        for p in products
        if p.stop_day is None
    ]
    movers.sort(key=lambda m: -m[0])
    low = {(b, p.sku) for _, b, p in rng.sample(movers[:60], LOW_STOCK_ROWS)}

    rows: list[list[str]] = []
    low_rows: list[dict[str, Any]] = []
    for branch in BRANCHES:
        for product in products:
            key = (branch, product.sku)
            recent = stats.recent.get(key, 0.0) / window
            overall = stats.total.get(key, 0.0) / days
            if product.stop_day is not None:
                qty = rng.randint(8, 45)
            elif key in low:
                qty = int(recent * rng.uniform(0.2, 1.8))
            else:
                qty = math.ceil(max(recent, overall) * rng.uniform(6, 30)) + rng.randint(2, 8)
            rows.append([branch, product.sku, product.name, str(qty), fmt_day(end)])
            if recent > 0 and qty < 2 * recent:
                low_rows.append(
                    {
                        "branch": branch,
                        "sku": product.sku,
                        "name": product.name,
                        "qty_on_hand": qty,
                        "avg_daily_units": round(recent, 2),
                        "days_of_cover": round(qty / recent, 2),
                    }
                )
    return rows, low_rows


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------
def write_csv(path: Path, header: list[str], rows: list[list[str]], encoding: str) -> None:
    with path.open("w", newline="", encoding=encoding) as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def cost_change_rows(cost_changed: list[Product]) -> list[list[str]]:
    """Earlier cost(s) of each changed product, with the date each one started."""
    rows: list[list[str]] = []
    for p in cost_changed:
        for valid_from, cost in p.cost_history[:-1]:
            rows.append([p.sku, p.name, p.category, p.unit, f"{cost:.2f}", fmt_day(valid_from)])
    return rows


def promotion_facts(promotions: list[Promotion]) -> list[dict[str, Any]]:
    facts = []
    for promo in promotions:
        items = []
        for p in promo.products:
            _, _, promo_price, uplift = next(x for x in p.promos if x[0] == promo.start)
            items.append(
                {
                    "sku": p.sku,
                    "name": p.name,
                    "regular_price": p.price,
                    "promo_price": promo_price,
                    "discount_pct": round(100 * (1 - promo_price / p.price), 1),
                    "demand_uplift": uplift,
                }
            )
        facts.append(
            {
                "id": f"PROMO-{promo.number}",
                "start": promo.start.isoformat(),
                "end": promo.end.isoformat(),
                "days": (promo.end - promo.start).days + 1,
                "products": items,
            }
        )
    return facts


def price_change_facts(price_changed: list[Product]) -> list[dict[str, Any]]:
    return [
        {
            "sku": p.sku,
            "name": p.name,
            "elasticity": p.elasticity,
            "kind": "elastic" if (p.elasticity or 0) <= -1 else "inelastic",
            "start_price": p.price,
            "changes": [{"date": d.isoformat(), "price": v} for d, v in p.price_steps],
        }
        for p in sorted(price_changed, key=lambda p: p.sku)
    ]


def cost_change_facts(cost_changed: list[Product]) -> list[dict[str, Any]]:
    return [
        {
            "sku": p.sku,
            "name": p.name,
            "costs": [{"valid_from": d.isoformat(), "cost": c} for d, c in p.cost_history],
            "latest_cost": p.cost,
            "price_changed": bool(p.price_steps),
            "margin_squeeze": is_squeeze(p),
        }
        for p in cost_changed
    ]


def is_squeeze(product: Product) -> bool:
    """Cost went up but the selling price never changed."""
    return (
        bool(product.cost_history)
        and product.cost > product.cost_history[0][1]
        and not product.price_steps
        and not product.promos
    )


def dead_stock_facts(dead: list[Product], stats: SalesStats, end: date) -> list[dict[str, Any]]:
    facts = []
    for p in dead:
        last = stats.last_sale.get(p.sku)
        facts.append(
            {
                "sku": p.sku,
                "name": p.name,
                "last_sale": last.isoformat() if last else None,
                "days_without_sales": (end - last).days if last else None,
            }
        )
    return facts


def build_summary(
    products: list[Product],
    sales: list[SaleRow],
    stock_rows: int,
    start: date,
    end: date,
    seed: int,
    events: dict[str, Any],
) -> dict[str, Any]:
    """Counts and planted facts, saved as summary.json."""
    by_name = {p.name: p for p in products}
    # Each pair: original SKU and name, then the variant SKU and name.
    pairs = [[by_name[a].sku, a, by_name[b].sku, b] for a, b in NAME_VARIANTS]
    bad = dict.fromkeys(BAD_ROW_KINDS, 0)
    for row in sales:
        if row.kind not in ("ok", "refund", "duplicate"):
            bad[row.kind] += 1
    good_bills = {(r.values[0], r.values[1]) for r in sales if r.kind in ("ok", "refund")}
    refund_bills = {(r.values[0], r.values[1]) for r in sales if r.kind == "refund"}
    bills_by_branch = dict.fromkeys(BRANCHES, 0)
    for branch, _ in good_bills:
        bills_by_branch[branch] += 1
    stats: SalesStats = events["stats"]
    quiet_since = end - timedelta(days=60)
    no_recent_sales = [p.sku for p in products if stats.last_sale.get(p.sku, start) <= quiet_since]
    squeeze = [p.sku for p in events["cost_changed"] if is_squeeze(p)]
    return {
        "seed": seed,
        "branches": list(BRANCHES),
        "period": {
            "start": start.isoformat(),
            "end": end.isoformat(),
            "days": (end - start).days + 1,
        },
        "patterns": {
            "weekday_factors_mon_to_sun": WEEKDAY_FACTORS,
            "payday": "days 1-5 of the month busiest, days 25+ quieter",
            "trend": f"bills grow about {TREND:.0%} over the period",
        },
        "products": len(products),
        "categories": len(CATALOG),
        "variant_pairs": pairs,
        "sales_rows_total": len(sales),
        "bills_total": len(good_bills),
        "bills_by_branch": bills_by_branch,
        "refund_bills": len(refund_bills),
        "bad_rows": bad,
        "duplicate_lines": sum(1 for r in sales if r.kind == "duplicate"),
        "promotions": promotion_facts(events["promotions"]),
        "price_change_products": price_change_facts(events["price_changed"]),
        "price_changes": sum(len(p.price_steps) for p in products),
        "cost_changes": cost_change_facts(events["cost_changed"]),
        "margin_squeeze_skus": squeeze,
        "stock_rows": stock_rows,
        "stock_as_of": end.isoformat(),
        "low_stock_rule": f"qty on hand < 2 days of average sales over the last {RECENT_DAYS} days",
        "low_stock_rows": events["low_rows"],
        "dead_stock": dead_stock_facts(events["dead"], stats, end),
        "dead_stock_skus": [p.sku for p in events["dead"]],
        "no_sales_last_60_days": no_recent_sales,
    }


def print_summary(summary: dict[str, Any], out: Path) -> None:
    period = summary["period"]
    squeeze = len(summary["margin_squeeze_skus"])
    print(f"Demo data written to {out}")
    print(f"  Dates:      {period['start']} to {period['end']} ({period['days']} days)")
    print(f"  Branches:   {', '.join(summary['branches'])}")
    print(f"  Products:   {summary['products']} ({len(summary['variant_pairs'])} name variants)")
    print(f"  Bills:      {summary['bills_total']} ({summary['refund_bills']} refunds)")
    print(f"  Sales rows: {summary['sales_rows_total']}")
    print(f"  Bad rows:   {summary['bad_rows']}")
    print(f"  Duplicates: {summary['duplicate_lines']}")
    print(f"  Promotions: {len(summary['promotions'])}")
    print(
        f"  Prices:     {len(summary['price_change_products'])} products, "
        f"{summary['price_changes']} changes"
    )
    print(f"  Costs:      {len(summary['cost_changes'])} products ({squeeze} margin squeeze)")
    print(f"  Stock rows: {summary['stock_rows']} ({len(summary['low_stock_rows'])} low)")
    print(f"  Dead stock: {len(summary['dead_stock_skus'])} products")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Make demo store CSV files.")
    parser.add_argument("--out", type=Path, default=Path("ml/data/demo"), help="output folder")
    parser.add_argument("--days", type=int, default=182, help="number of days of sales")
    parser.add_argument(
        "--end-date",
        type=date.fromisoformat,
        default=date.today() - timedelta(days=1),
        help="last day of sales, YYYY-MM-DD (default: yesterday)",
    )
    parser.add_argument("--seed", type=int, default=42, help="random seed")
    args = parser.parse_args()
    if args.days < 1:
        parser.error("--days must be at least 1")
    return args


def main() -> None:
    args = parse_args()
    rng = random.Random(args.seed)
    end: date = args.end_date
    days: int = args.days
    start = end - timedelta(days=days - 1)
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)

    products = build_products(rng)
    set_prices(products, rng)
    price_changed: list[Product] = []
    promotions: list[Promotion] = []
    cost_changed: list[Product] = []
    dead: list[Product] = []
    if days >= EVENT_MIN_DAYS:
        price_changed = plan_price_changes(products, start, days, rng)
        promotions = plan_promotions(products, start, days, rng)
        cost_changed = plan_cost_changes(products, price_changed, start, days, rng)
    if days >= DEAD_MIN_DAYS:
        dead = plan_dead_stock(products, end, days, rng)

    sales, stats = generate_sales(products, start, days, rng)
    plain = [p for p in products if not (p.price_steps or p.promos or p.cost_history or p.stop_day)]
    sales.extend(make_bad_rows(plain, start, end, days, rng))
    sales.sort(key=lambda r: r.when)  # stable: bad rows slot in by time
    sales = add_duplicates(sales, 2, rng)
    stock, low_rows = build_stock(products, stats, days, end, rng)

    product_rows = [[p.sku, p.name, p.category, p.unit, f"{p.cost:.2f}"] for p in products]
    write_csv(out / "products.csv", PRODUCT_HEADER, product_rows, "utf-8")
    write_csv(out / "sales.csv", SALES_HEADER, [r.values for r in sales], "utf-8-sig")
    write_csv(out / "stock.csv", STOCK_HEADER, stock, "utf-8")
    write_csv(out / "cost_changes.csv", COST_HEADER, cost_change_rows(cost_changed), "utf-8")

    events = {
        "stats": stats,
        "promotions": promotions,
        "price_changed": price_changed,
        "cost_changed": cost_changed,
        "low_rows": low_rows,
        "dead": dead,
    }
    summary = build_summary(products, sales, len(stock), start, end, args.seed, events)
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print_summary(summary, out)


if __name__ == "__main__":
    main()
