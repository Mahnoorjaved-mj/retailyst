"""Make a small demo grocery store as CSV files for the Data Hub upload feature.

What it makes
-------------
A made-up Pakistani grocery supermarket with 3 branches (BR01, BR02, BR03).
The script writes four files into the output folder:

* ``products.csv`` - about 300 products in 12 categories (SKU, name, category, unit, cost).
  About 10 products are listed twice with a slightly different name (for example
  "Nestle Milk Pak 1L" and "Nestle Milk Pak 1 Ltr"), so the duplicate finder has work to do.
* ``sales.csv`` - one row per bill line for the last ``--days`` days (saved as UTF-8 with BOM,
  like many POS exports). It has busy weekends, a small growth trend, popular products,
  products that are often bought together, a few refunds, and a handful of bad rows and
  duplicate lines on purpose, so the upload checks can catch them.
* ``stock.csv`` - stock on hand for every product in every branch on the end date.
* ``summary.json`` - counts of what was written (also printed to the screen).

The same seed always gives the same data for the same end date.

How to run
----------
From the repo root, with the virtual environment active::

    python tools/make_demo_data.py
    python tools/make_demo_data.py --days 60 --end-date 2026-11-30 --seed 7

Options: ``--out`` (default ``ml/data/demo``), ``--days`` (default 90),
``--end-date`` YYYY-MM-DD (default yesterday) and ``--seed`` (default 42).
"""

import argparse
import csv
import json
import random
from dataclasses import dataclass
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

BRANCHES: dict[str, int] = {"BR01": 132, "BR02": 120, "BR03": 108}  # base bills per day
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
PRICE_CHANGES = 6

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


@dataclass
class Product:
    sku: str
    name: str
    category: str
    unit: str
    cost: float
    tag: str
    weight: float = 1.0
    price: float = 0.0
    new_price: float | None = None

    @property
    def weighed(self) -> bool:
        return self.unit == "kg"


@dataclass
class SaleRow:
    when: datetime
    kind: str  # "ok", "refund" or a bad-row type
    values: list[str]


class Picker:
    """Weighted random choice that is fast for many draws."""

    def __init__(self, items: list[Product]) -> None:
        self.items = items
        total = 0.0
        self.cum: list[float] = []
        for item in items:
            total += item.weight
            self.cum.append(total)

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


def set_prices(products: list[Product], rng: random.Random) -> list[Product]:
    """Selling price = cost * 1.15-1.35. A few products get one price rise mid-period."""
    for product in products:
        product.price = round(product.cost * rng.uniform(1.15, 1.35), 2)
    changed = rng.sample(products, PRICE_CHANGES)
    for product in changed:
        product.new_price = round(product.price * rng.uniform(1.05, 1.10), 2)
    return changed


# ---------------------------------------------------------------------------
# Sales
# ---------------------------------------------------------------------------
def bills_for_day(base: int, day: date, day_index: int, days: int, rng: random.Random) -> int:
    """Number of bills for one branch on one day (weekend boost, small growth)."""
    weekend = 1.1 if day.weekday() in (4, 5, 6) else 1.0
    trend = 1.0 + 0.06 * day_index / max(days - 1, 1)
    count = round(base * weekend * trend * rng.uniform(0.94, 1.06))
    return max(100, min(160, count))


def bill_times(day: date, count: int, rng: random.Random) -> list[datetime]:
    """Random sorted bill times during shop hours."""
    hours = rng.choices(OPEN_HOURS, weights=HOUR_WEIGHTS, k=count)
    start = datetime(day.year, day.month, day.day)
    times = [start + timedelta(hours=h, minutes=rng.randrange(60)) for h in hours]
    return sorted(times)


def choose_bill_products(
    rng: random.Random, picker: Picker, tag_pickers: dict[str, Picker]
) -> list[Product]:
    """Pick the products of one bill, sometimes starting with a 'bought together' basket."""
    size = rng.choices(LINES_PER_BILL, cum_weights=LINES_CUM, k=1)[0]
    chosen: list[Product] = []
    if size >= 2 and rng.random() < BASKET_RATE:
        tags = rng.choices([b[0] for b in BASKETS], weights=[b[1] for b in BASKETS], k=1)[0]
        for position, tag in enumerate(tags):
            if position >= 2 and rng.random() > 0.7:
                continue
            chosen.append(tag_pickers[tag].pick(rng))
        chosen = chosen[:size]

    seen = {p.sku for p in chosen}
    while len(chosen) < size:
        product = picker.pick(rng)
        if product.sku not in seen:
            seen.add(product.sku)
            chosen.append(product)
    return chosen


def pick_qty(product: Product, rng: random.Random) -> float:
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


def price_on(product: Product, day: date, change_day: date) -> float:
    if product.new_price is not None and day >= change_day:
        return product.new_price
    return product.price


def make_bill_rows(
    branch: str,
    bill_no: str,
    when: datetime,
    products: list[Product],
    change_day: date,
    rng: random.Random,
) -> list[SaleRow]:
    refund = rng.random() < REFUND_RATE
    date_text = fmt_when(when)
    rows: list[SaleRow] = []
    for product in products:
        qty = pick_qty(product, rng)
        price = price_on(product, when.date(), change_day)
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
) -> tuple[list[SaleRow], dict[tuple[str, str], float]]:
    """Make all normal bills. Returns rows sorted by time and units sold per branch/SKU."""
    picker = Picker(products)
    tags = {p.tag for p in products if p.tag}
    tag_pickers = {t: Picker([p for p in products if p.tag == t]) for t in tags}
    change_day = start + timedelta(days=days // 2)
    counters = dict.fromkeys(BRANCHES, 0)
    sold: dict[tuple[str, str], float] = {}
    rows: list[SaleRow] = []

    for day_index in range(days):
        day = start + timedelta(days=day_index)
        day_rows: list[SaleRow] = []
        for branch, base in BRANCHES.items():
            count = bills_for_day(base, day, day_index, days, rng)
            for when in bill_times(day, count, rng):
                counters[branch] += 1
                bill_no = f"{branch}-{counters[branch]:06d}"
                items = choose_bill_products(rng, picker, tag_pickers)
                bill_rows = make_bill_rows(branch, bill_no, when, items, change_day, rng)
                for product, row in zip(items, bill_rows, strict=True):
                    key = (branch, product.sku)
                    sold[key] = sold.get(key, 0.0) + abs(float(row.values[5]))
                day_rows.extend(bill_rows)
        day_rows.sort(key=lambda r: r.when)
        rows.extend(day_rows)
    return rows, sold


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
        price = -product.price if kind == "negative_price" else product.price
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
    sold: dict[tuple[str, str], float],
    days: int,
    end: date,
    rng: random.Random,
) -> list[list[str]]:
    """Stock on hand: a few days to a few weeks of cover, some items out of stock."""
    rows: list[list[str]] = []
    for branch in BRANCHES:
        for product in products:
            daily = sold.get((branch, product.sku), 0.0) / days
            if rng.random() < 0.05:
                qty = 0
            else:
                qty = round(daily * rng.uniform(2, 25)) + rng.randint(0, 6)
            rows.append([branch, product.sku, product.name, str(qty), end.strftime("%d/%m/%Y")])
    return rows


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------
def write_csv(path: Path, header: list[str], rows: list[list[str]], encoding: str) -> None:
    with path.open("w", newline="", encoding=encoding) as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def build_summary(
    products: list[Product],
    sales: list[SaleRow],
    stock_rows: int,
    start: date,
    end: date,
    seed: int,
) -> dict[str, Any]:
    """Counts of what was written, saved as summary.json."""
    by_name = {p.name: p for p in products}
    # Each pair: original SKU and name, then the variant SKU and name.
    pairs = [[by_name[a].sku, a, by_name[b].sku, b] for a, b in NAME_VARIANTS]
    bad = dict.fromkeys(BAD_ROW_KINDS, 0)
    for row in sales:
        if row.kind not in ("ok", "refund", "duplicate"):
            bad[row.kind] += 1
    good_bills = {(r.values[0], r.values[1]) for r in sales if r.kind in ("ok", "refund")}
    refund_bills = {(r.values[0], r.values[1]) for r in sales if r.kind == "refund"}
    return {
        "seed": seed,
        "branches": list(BRANCHES),
        "date_range": {"start": start.isoformat(), "end": end.isoformat()},
        "products": len(products),
        "categories": len(CATALOG),
        "variant_pairs": pairs,
        "sales_rows_total": len(sales),
        "bills_total": len(good_bills),
        "refund_bills": len(refund_bills),
        "bad_rows": bad,
        "duplicate_lines": sum(1 for r in sales if r.kind == "duplicate"),
        "price_changes": sum(1 for p in products if p.new_price is not None),
        "stock_rows": stock_rows,
    }


def print_summary(summary: dict[str, Any], out: Path) -> None:
    dates = summary["date_range"]
    print(f"Demo data written to {out}")
    print(f"  Dates:      {dates['start']} to {dates['end']}")
    print(f"  Branches:   {', '.join(summary['branches'])}")
    print(f"  Products:   {summary['products']} ({len(summary['variant_pairs'])} name variants)")
    print(f"  Bills:      {summary['bills_total']} ({summary['refund_bills']} refunds)")
    print(f"  Sales rows: {summary['sales_rows_total']}")
    print(f"  Bad rows:   {summary['bad_rows']}")
    print(f"  Duplicates: {summary['duplicate_lines']}")
    print(f"  Stock rows: {summary['stock_rows']}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Make demo store CSV files.")
    parser.add_argument("--out", type=Path, default=Path("ml/data/demo"), help="output folder")
    parser.add_argument("--days", type=int, default=90, help="number of days of sales")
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
    start = end - timedelta(days=args.days - 1)
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)

    products = build_products(rng)
    set_prices(products, rng)
    sales, sold = generate_sales(products, start, args.days, rng)
    sales.extend(make_bad_rows(products, start, end, args.days, rng))
    sales.sort(key=lambda r: r.when)  # stable: bad rows slot in by time
    sales = add_duplicates(sales, 2, rng)
    stock = build_stock(products, sold, args.days, end, rng)

    product_rows = [[p.sku, p.name, p.category, p.unit, f"{p.cost:.2f}"] for p in products]
    write_csv(out / "products.csv", PRODUCT_HEADER, product_rows, "utf-8")
    write_csv(out / "sales.csv", SALES_HEADER, [r.values for r in sales], "utf-8-sig")
    write_csv(out / "stock.csv", STOCK_HEADER, stock, "utf-8")

    summary = build_summary(products, sales, len(stock), start, end, args.seed)
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print_summary(summary, out)


if __name__ == "__main__":
    main()
