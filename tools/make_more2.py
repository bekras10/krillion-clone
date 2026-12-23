#!/usr/bin/env python3
"""Write data/more2.txt: about 1050 extra prompts with mixed familiarity."""
import csv
import json
import re
import unicodedata
import urllib.request
from collections import defaultdict
from pathlib import Path

from wordfreq import zipf_frequency

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path("/tmp/krillion-data")
OUT = ROOT / "data" / "more2.txt"
FAMOUS_OUT = ROOT / "data" / "famous.txt"
CITY_SEEDS_OUT = ROOT / "data" / "city_seeds.json"
ORDER_SEEDS_OUT = ROOT / "data" / "order_seeds.json"
TARGET = 1050

import importlib.util
_spec = importlib.util.spec_from_file_location("build_bank", ROOT / "tools" / "build_bank.py")
_bank = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_bank)

CORPORA = [
    "animals/birds_north_america.json", "animals/cats.json", "animals/common.json",
    "animals/dinosaurs.json", "animals/dogs.json", "animals/horses.json", "animals/rabbits.json",
    "architecture/rooms.json", "art/isms.json", "books/academic_subjects.json",
    "colors/crayola.json", "corporations/cars.json", "corporations/fortune500.json",
    "corporations/newspapers.json", "film-tv/popular-movies.json", "film-tv/tv_shows.json",
    "film-tv/game-of-thrones-houses.json", "foods/beer_styles.json", "foods/breads_and_pastries.json",
    "foods/condiments.json", "foods/fish.json", "foods/fruits.json", "foods/herbs_n_spices.json",
    "foods/hot_peppers.json", "foods/iba_cocktails.json", "foods/sausages.json",
    "foods/vegetables.json", "games/pokemon.json", "games/board_games.json",
    "games/wrestling_moves.json", "geography/canadian_municipalities.json",
    "geography/countries.json", "geography/english_towns_cities.json",
    "geography/japanese_prefectures.json", "geography/nationalities.json",
    "geography/rivers.json", "geography/us_state_capitals.json", "geography/winds.json",
    "humans/authors.json", "humans/britishActors.json", "humans/celebrities.json",
    "humans/occupations.json", "humans/scientists.json", "humans/tolkienCharacterNames.json",
    "humans/wrestlers.json", "materials/fabrics.json", "materials/gemstones.json",
    "materials/layperson-metals.json", "music/genres.json", "music/instruments.json",
    "music/rock_hall_of_fame.json", "mythology/greek_titans.json", "mythology/monsters.json",
    "mythology/roman_deities.json", "objects/clothing.json", "objects/objects.json",
    "plants/flowers.json", "plants/plants.json", "science/weather_conditions.json",
    "sports/football/laliga_teams.json", "sports/football/serieA.json", "sports/olympics.json",
    "sports/sports.json", "technology/appliances.json", "technology/knots.json",
    "foods/apple_cultivars.json", "foods/menuItems.json", "colors/wikipedia.json",
    "geography/us_metropolitan_areas.json", "geography/nyc_neighborhood_zips.json",
    "geography/sf_neighborhoods.json", "geography/london_underground_stations.json",
    "games/board_games.json", "plants/flowers.json", "music/instruments.json",
    "animals/dogs.json", "corporations/cars.json",
]
OTHER = {
    "world-cities.csv": "https://raw.githubusercontent.com/datasets/world-cities/master/data/world-cities.csv",
}

POKE_TYPES = {
    1: "Normal", 2: "Fighting", 3: "Flying", 4: "Poison", 5: "Ground", 6: "Rock",
    7: "Bug", 8: "Ghost", 9: "Steel", 10: "Fire", 11: "Water", 12: "Grass",
    13: "Electric", 14: "Psychic", 15: "Ice", 16: "Dragon", 17: "Dark", 18: "Fairy",
}

STOP_OCC = re.compile(
    r"tender|operator|except|all other|machine|assembler|laborer|helper|"
    r"technician|installer|repairer|setter|cutter|worker|clerk$",
    re.I,
)


def fetch(url, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    req = urllib.request.Request(url, headers={"User-Agent": "krillion-bank"})
    with urllib.request.urlopen(req, timeout=60) as r:
        dest.write_bytes(r.read())
    return dest


def ensure_data():
    CACHE.mkdir(parents=True, exist_ok=True)
    base = "https://raw.githubusercontent.com/dariusk/corpora/master/data/"
    for rel in CORPORA:
        fetch(base + rel, CACHE / rel.replace("/", "__"))
    for name, url in OTHER.items():
        fetch(url, CACHE / name)


def load_json(rel):
    return json.loads((CACHE / rel.replace("/", "__")).read_text())


def squash(s):
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = s.lower().replace("&", " and ").replace("+", " plus ").replace("#", " sharp ")
    return re.sub(r"[^a-z0-9]+", "", s)


def zipf(name):
    return _bank.familiarity([name])


def celebrity_ok(name):
    n = clean(name) or titleish(name)
    if not n:
        return False
    low = n.lower()
    if low.startswith("the ") or low.endswith(" band") or low.startswith("dj "):
        return False
    if low in {"foo fighters", "jonas brothers", "rolling stones", "vampire weekend", "zac brown band"}:
        return False
    return True


def city_ok(name):
    n = clean(name) or titleish(name)
    if not n:
        return False
    if re.search(r"\d", n):
        return False
    if re.search(r"district|arrondissement|county|township|census|unincorporated", n, re.I):
        return False
    if n.count("-") >= 2 or n.count(" ") >= 4:
        return False
    return True


US_CITY_SEEDS = {
    "Alabama": ["Birmingham", "Montgomery", "Mobile", "Huntsville", "Tuscaloosa"],
    "Alaska": ["Anchorage", "Fairbanks", "Juneau"],
    "Arizona": ["Phoenix", "Tucson", "Mesa", "Scottsdale", "Flagstaff", "Tempe"],
    "Arkansas": ["Little Rock", "Fayetteville", "Fort Smith"],
    "California": ["Los Angeles", "San Francisco", "San Diego", "San Jose", "Sacramento", "Oakland", "Fresno", "Long Beach", "Anaheim", "Santa Monica", "Berkeley", "Palo Alto"],
    "Colorado": ["Denver", "Colorado Springs", "Boulder", "Aurora", "Fort Collins"],
    "Connecticut": ["Hartford", "New Haven", "Stamford", "Bridgeport"],
    "Delaware": ["Wilmington", "Dover", "Newark"],
    "Florida": ["Miami", "Orlando", "Tampa", "Jacksonville", "Tallahassee", "Key West", "Fort Lauderdale"],
    "Georgia": ["Atlanta", "Savannah", "Augusta", "Athens", "Macon"],
    "Hawaii": ["Honolulu", "Hilo", "Kailua"],
    "Idaho": ["Boise", "Idaho Falls", "Pocatello"],
    "Illinois": ["Chicago", "Springfield", "Naperville", "Peoria", "Rockford"],
    "Indiana": ["Indianapolis", "Fort Wayne", "Bloomington", "South Bend"],
    "Iowa": ["Des Moines", "Cedar Rapids", "Iowa City", "Davenport"],
    "Kansas": ["Wichita", "Kansas City", "Topeka", "Lawrence"],
    "Kentucky": ["Louisville", "Lexington", "Frankfort", "Bowling Green"],
    "Louisiana": ["New Orleans", "Baton Rouge", "Shreveport", "Lafayette"],
    "Maine": ["Portland", "Augusta", "Bangor"],
    "Maryland": ["Baltimore", "Annapolis", "Frederick", "Rockville"],
    "Massachusetts": ["Boston", "Cambridge", "Worcester", "Salem", "Springfield"],
    "Michigan": ["Detroit", "Ann Arbor", "Grand Rapids", "Lansing", "Flint"],
    "Minnesota": ["Minneapolis", "Saint Paul", "Duluth", "Rochester"],
    "Mississippi": ["Jackson", "Gulfport", "Oxford"],
    "Missouri": ["Kansas City", "St. Louis", "Springfield", "Columbia"],
    "Montana": ["Billings", "Missoula", "Helena", "Bozeman"],
    "Nebraska": ["Omaha", "Lincoln"],
    "Nevada": ["Las Vegas", "Reno", "Henderson", "Carson City"],
    "New Hampshire": ["Manchester", "Concord", "Nashua"],
    "New Jersey": ["Newark", "Jersey City", "Atlantic City", "Princeton", "Hoboken"],
    "New Mexico": ["Albuquerque", "Santa Fe", "Las Cruces"],
    "New York": ["New York", "Buffalo", "Rochester", "Albany", "Syracuse", "Yonkers"],
    "North Carolina": ["Charlotte", "Raleigh", "Durham", "Asheville", "Greensboro"],
    "North Dakota": ["Fargo", "Bismarck", "Grand Forks"],
    "Ohio": ["Columbus", "Cleveland", "Cincinnati", "Toledo", "Akron", "Dayton"],
    "Oklahoma": ["Oklahoma City", "Tulsa", "Norman"],
    "Oregon": ["Portland", "Eugene", "Salem", "Bend"],
    "Pennsylvania": ["Philadelphia", "Pittsburgh", "Harrisburg", "Allentown", "Erie"],
    "Rhode Island": ["Providence", "Newport", "Warwick"],
    "South Carolina": ["Charleston", "Columbia", "Myrtle Beach", "Greenville"],
    "South Dakota": ["Sioux Falls", "Rapid City", "Pierre"],
    "Tennessee": ["Nashville", "Memphis", "Knoxville", "Chattanooga"],
    "Texas": ["Houston", "Dallas", "Austin", "San Antonio", "Fort Worth", "El Paso"],
    "Utah": ["Salt Lake City", "Provo", "Ogden", "Park City"],
    "Vermont": ["Burlington", "Montpelier"],
    "Virginia": ["Virginia Beach", "Richmond", "Norfolk", "Arlington", "Alexandria"],
    "Washington": ["Seattle", "Spokane", "Tacoma", "Olympia", "Bellevue"],
    "West Virginia": ["Charleston", "Morgantown", "Huntington"],
    "Wisconsin": ["Milwaukee", "Madison", "Green Bay"],
    "Wyoming": ["Cheyenne", "Jackson", "Casper"],
}

WORLD_CITY_SEEDS = {
    "France": ["Paris", "Lyon", "Marseille", "Nice", "Toulouse", "Bordeaux", "Lille", "Nantes", "Strasbourg", "Cannes"],
    "Germany": ["Berlin", "Munich", "Hamburg", "Frankfurt", "Cologne", "Stuttgart", "Dresden"],
    "Italy": ["Rome", "Milan", "Venice", "Florence", "Naples", "Turin", "Bologna"],
    "Spain": ["Madrid", "Barcelona", "Seville", "Valencia", "Bilbao", "Granada"],
    "United Kingdom": ["London", "Manchester", "Edinburgh", "Glasgow", "Liverpool", "Birmingham", "Oxford", "Cambridge"],
    "Japan": ["Tokyo", "Osaka", "Kyoto", "Yokohama", "Sapporo", "Hiroshima", "Nagoya"],
    "China": ["Beijing", "Shanghai", "Guangzhou", "Shenzhen", "Chengdu", "Hong Kong"],
    "India": ["Mumbai", "Delhi", "Bangalore", "Kolkata", "Chennai", "Hyderabad", "Jaipur"],
    "Brazil": ["Sao Paulo", "Rio de Janeiro", "Brasilia", "Salvador", "Recife"],
    "Mexico": ["Mexico City", "Guadalajara", "Monterrey", "Cancun", "Tijuana"],
    "Canada": ["Toronto", "Vancouver", "Montreal", "Ottawa", "Calgary", "Quebec"],
    "Australia": ["Sydney", "Melbourne", "Brisbane", "Perth", "Adelaide", "Canberra"],
    "Russia": ["Moscow", "Saint Petersburg", "Novosibirsk", "Sochi"],
    "South Korea": ["Seoul", "Busan", "Incheon"],
    "Turkey": ["Istanbul", "Ankara", "Izmir"],
    "Egypt": ["Cairo", "Alexandria", "Giza", "Luxor"],
    "South Africa": ["Johannesburg", "Cape Town", "Durban", "Pretoria"],
    "Argentina": ["Buenos Aires", "Cordoba", "Mendoza"],
    "Netherlands": ["Amsterdam", "Rotterdam", "The Hague", "Utrecht"],
    "Sweden": ["Stockholm", "Gothenburg", "Malmo"],
    "Greece": ["Athens", "Thessaloniki", "Heraklion"],
    "Portugal": ["Lisbon", "Porto", "Faro"],
    "Ireland": ["Dublin", "Cork", "Galway"],
    "Switzerland": ["Zurich", "Geneva", "Bern", "Basel"],
    "Austria": ["Vienna", "Salzburg", "Innsbruck"],
    "Poland": ["Warsaw", "Krakow", "Gdansk"],
    "Thailand": ["Bangkok", "Chiang Mai", "Phuket"],
    "Vietnam": ["Hanoi", "Ho Chi Minh City", "Da Nang"],
    "Indonesia": ["Jakarta", "Bali", "Surabaya"],
    "Philippines": ["Manila", "Cebu", "Davao"],
    "Nigeria": ["Lagos", "Abuja", "Kano"],
    "Kenya": ["Nairobi", "Mombasa"],
    "Morocco": ["Casablanca", "Marrakech", "Rabat", "Fes"],
    "Israel": ["Jerusalem", "Tel Aviv", "Haifa"],
    "United Arab Emirates": ["Dubai", "Abu Dhabi", "Sharjah"],
    "Saudi Arabia": ["Riyadh", "Jeddah", "Mecca", "Medina"],
    "Pakistan": ["Karachi", "Lahore", "Islamabad"],
    "Bangladesh": ["Dhaka", "Chittagong"],
    "Colombia": ["Bogota", "Medellin", "Cartagena", "Cali"],
    "Chile": ["Santiago", "Valparaiso"],
    "Peru": ["Lima", "Cusco", "Arequipa"],
    "Cuba": ["Havana", "Santiago de Cuba"],
    "Jamaica": ["Kingston", "Montego Bay"],
    "New Zealand": ["Auckland", "Wellington", "Christchurch", "Queenstown"],
    "Singapore": ["Singapore"],
    "Malaysia": ["Kuala Lumpur", "Penang", "Johor Bahru"],
    "Taiwan": ["Taipei", "Kaohsiung", "Taichung"],
    "Hong Kong": ["Hong Kong"],
    "Norway": ["Oslo", "Bergen", "Trondheim"],
    "Denmark": ["Copenhagen", "Aarhus"],
    "Finland": ["Helsinki", "Tampere", "Turku"],
    "Belgium": ["Brussels", "Antwerp", "Bruges", "Ghent"],
    "Czechia": ["Prague", "Brno"],
    "Hungary": ["Budapest", "Debrecen"],
    "Romania": ["Bucharest", "Cluj Napoca"],
    "Ukraine": ["Kyiv", "Lviv", "Odesa", "Kharkiv"],
    "Croatia": ["Zagreb", "Split", "Dubrovnik"],
    "Iceland": ["Reykjavik"],
}


def clean(name):
    if name is None:
        return ""
    s = str(name).strip()
    s = re.sub(r"\s*\(\d{4}\)\s*$", "", s)
    s = s.replace(" ,", ",").strip(" -")
    if not s or "," in s or "=" in s or "`" in s or "${" in s:
        return ""
    if len(s) < 2 or len(s) > 48:
        return ""
    if s.lower() in {"fish", "cooking fish", "nut", "dip", "top", "zip", "rep", "duck", "stuff"}:
        return ""
    if re.search(r"\b(wait|not a |is not|not xbox)\b", s, re.I):
        return ""
    return s


def titleish(name):
    s = clean(name)
    if not s:
        return ""
    if s.islower() or s.isupper():
        return s.title() if not s.isupper() or len(s) > 4 else s
    return s


def unique(names):
    out, seen = [], set()
    for raw in names:
        n = titleish(raw) if isinstance(raw, str) else clean(raw)
        if not n:
            n = clean(raw)
        if not n:
            continue
        key = squash(n)
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(n)
    return out


def spread(names, cap=42, min_n=8, keep_order=False):
    names = unique(names)
    if len(names) < min_n:
        return None
    ranked = names if keep_order else sorted(names, key=lambda n: (-zipf(n), n.lower()))
    if len(ranked) <= cap:
        return ranked
    famous_n = max(8, cap // 2)
    famous = ranked[:famous_n]
    rest = ranked[famous_n:]
    need = cap - len(famous)
    if need <= 0 or not rest:
        return famous[:cap]
    step = max(1, len(rest) / need)
    picked = [rest[min(len(rest) - 1, int(i * step))] for i in range(need)]
    picked[-1] = rest[-1]
    return unique(famous + picked)


def existing_titles():
    titles = set()
    for path in [ROOT / "data" / "existing.txt", ROOT / "data" / "more.txt"]:
        for line in path.read_text().splitlines():
            if line.startswith("# "):
                titles.add(line[2:].strip().lower())
    return titles


class Bank:
    def __init__(self):
        self.seen = existing_titles()
        self.items = []  # (priority, prompt, answers)
        self.ordered = set()

    def add(self, prompt, answers, priority, min_n=8, cap=42, keep_order=False):
        prompt = prompt.strip()
        if not prompt or prompt.lower() in self.seen:
            return False
        if "`" in prompt or "${" in prompt:
            return False
        kept = spread(answers, cap=cap, min_n=min_n, keep_order=keep_order)
        if not kept:
            return False
        self.seen.add(prompt.lower())
        self.items.append((priority, prompt, kept))
        if keep_order:
            self.ordered.add(prompt)
        return True


def letters_of(names, min_n=8):
    buckets = defaultdict(list)
    for n in unique(names):
        ch = next((c.upper() for c in n if c.isalpha()), "")
        if ch:
            buckets[ch].append(n)
    return {k: v for k, v in buckets.items() if len(v) >= min_n}


def add_letters(bank, label, names, priority, min_n=8):
    for letter, group in sorted(letters_of(names, min_n=min_n).items()):
        bank.add(f"Name {label} starting with {letter}", group, priority, min_n=min_n)


CURATED = r'''
# Name a candy or chocolate bar
Snickers, Kit Kat, M&M, Reese's, Skittles, Twix, Hershey Bar, Milky Way, Butterfinger, Starburst, Sour Patch Kids, Swedish Fish, Gummy Bears, Twizzlers, Nerds, Airheads, Junior Mints, Milk Duds, Whoppers, Charleston Chew, 3 Musketeers, Almond Joy, Mounds, Baby Ruth, Crunch, Payday, Heath, Take 5, Twirl, Cadbury Dairy Milk, Toblerone, Ferrero Rocher, Lindt, Godiva, Ghirardelli, York Peppermint Pattie, Peppermint Patty, Andes, Rolo, Smarties, Runts, Bottle Caps, Lemonhead, Jawbreaker, Gobstopper, Pop Rocks, Ring Pop, Blow Pop, Tootsie Roll, Tootsie Pop, Dum Dum, Jolly Rancher, Life Savers, Tic Tac, Mentos, Altoids, Mike and Ike, Hot Tamales, Dots, Junior Mint, 100 Grand, Baby Ruth, Butterfinger, Caramello, Crunchie, Flake, Picnic, Cherry Ripe, Violet Crumble, Tim Tam, Wagon Wheel

# Name a soft drink
Coca-Cola=Coke, Pepsi, Sprite, Dr Pepper, Mountain Dew, Fanta, 7 Up, Root Beer, Ginger Ale, Cream Soda, Orange Soda, Grape Soda, A&W, Barq's, Mug Root Beer, Sierra Mist, Crush, Sunkist, Canada Dry, Schweppes, Jarritos, Inca Kola, Irn Bru, Lucozade, Ribena, Vimto, Tango, Lilt, Fanta Orange, Diet Coke, Coke Zero, Pepsi Max, Cherry Coke, Vanilla Coke, Mr Pibb, RC Cola, Cheerwine, Jones Soda, Boylan, Virgil's, Sprecher, Faygo, Shasta, Big Red, Sun Drop, Mello Yello, Surge, Tab, Fresca, Squirt, Ting, Club Soda, Tonic Water, Bitter Lemon, Ginger Beer, Kombucha, Jarritos Tamarind

# Name a breakfast cereal
Cheerios, Frosted Flakes, Lucky Charms, Corn Flakes, Rice Krispies, Froot Loops, Cinnamon Toast Crunch, Honey Nut Cheerios, Raisin Bran, Special K, Frosted Mini Wheats, Cap'n Crunch, Cocoa Puffs, Trix, Apple Jacks, Golden Grahams, Cookie Crisp, Reese's Puffs, Count Chocula, Franken Berry, Boo Berry, Life, Wheaties, Chex, Honeycomb, Alpha Bits, Smacks, Corn Pops, Crispix, Grape Nuts, Shredded Wheat, All Bran, Fiber One, Kashi, Granola, Muesli, Weetabix, Shreddies, Coco Pops, Sugar Puffs, Ready Brek, Porridge, Oatmeal, Cream of Wheat, Malt O Meal, Quaker Oats, Just Right, Product 19, Total, Wheat Chex, Rice Chex, Corn Chex, Honey Bunches of Oats, Great Grains, Bear Naked, Cascadian Farm

# Name an ice cream flavor
Vanilla, Chocolate, Strawberry, Mint Chocolate Chip, Cookies and Cream, Cookie Dough, Rocky Road, Butter Pecan, Pistachio, Coffee, Mocha, Neapolitan, Superman, Rainbow Sherbet, Orange Sherbet, Lemon, Mango, Coconut, Green Tea, Black Sesame, Red Bean, Dulce de Leche, Salted Caramel, Caramel, Maple Walnut, Rum Raisin, Cherry Garcia, Phish Food, Half Baked, Americone Dream, Chunky Monkey, Chocolate Chip, Cookie Monster, Birthday Cake, Cotton Candy, Bubblegum, Banana, Peach, Blueberry, Raspberry, Black Cherry, Tin Roof, Moose Tracks, Pralines and Cream, Spumoni, Cassata, Gelato, Sorbet, Frozen Yogurt, Soft Serve, Halo Halo, Ube, Matcha, Lavender, Honey, Olive Oil, Goat Cheese, Bacon, Corn, Sweet Corn, Avocado, Durian, Black Licorice

# Name a fast food chain
McDonald's, Burger King, Wendy's, Taco Bell, KFC, Subway, Pizza Hut, Domino's, Papa John's, Chipotle, Chick-fil-A, Popeyes, Sonic, Arby's, Dairy Queen, Five Guys, In-N-Out, Shake Shack, Whataburger, Culver's, White Castle, Jack in the Box, Carl's Jr, Hardee's, Little Caesars, Papa Murphy's, Dunkin, Starbucks, Tim Hortons, Krispy Kreme, Panda Express, Qdoba, Moe's, Del Taco, El Pollo Loco, Wingstop, Buffalo Wild Wings, Raising Cane's, Zaxby's, Bojangles, Church's Chicken, Checkers, Rally's, Steak n Shake, A&W, Long John Silver's, Captain D, Jersey Mike's, Jimmy John's, Firehouse Subs, Potbelly, Panera, Noodles and Company, Olive Garden, Applebee's, Chili's, TGI Friday's, Outback, Red Lobster, IHOP, Denny's, Waffle House, Cracker Barrel

# Name a Mexican dish
Tacos, Burrito, Quesadilla, Enchilada, Tamale, Nachos, Fajitas, Guacamole, Salsa, Churro, Elote, Pozole, Menudo, Mole, Carnitas, Carne Asada, Al Pastor, Barbacoa, Cochinita Pibil, Chiles Rellenos, Chile Verde, Huevos Rancheros, Chilaquiles, Tostada, Sopes, Gorditas, Flautas, Taquitos, Chimichanga, Queso Fundido, Refried Beans, Mexican Rice, Pico de Gallo, Esquites, Agua Fresca, Horchata, Tres Leches, Flan, Pan Dulce, Conchas, Tlayuda, Birria, Menudo, Pozole Rojo, Tinga, Rajas, Caldo de Pollo, Tortilla Soup, Sopa de Lima, Cochinita, Discada, Machaca, Carne Apache, Ceviche, Aguachile, Tlacoyo, Huarache, Pambazo, Torta, Cemita

# Name an Italian dish
Pizza, Pasta, Lasagna, Spaghetti, Carbonara, Bolognese, Alfredo, Risotto, Gnocchi, Ravioli, Tiramisu, Gelato, Bruschetta, Caprese, Minestrone, Osso Buco, Saltimbocca, Chicken Parmesan, Eggplant Parmesan, Fettuccine Alfredo, Cacio e Pepe, Amatriciana, Puttanesca, Pesto, Linguine, Cannoli, Panna Cotta, Affogato, Focaccia, Ciabatta, Arancini, Supplì, Polenta, Ossobuco, Saltimbocca alla Romana, Piccata, Marsala, Saltimbocca, Carpaccio, Prosciutto, Mortadella, Burrata, Caponata, Ribollita, Panzanella, Vitello Tonnato, Bagna Cauda, Porchetta, Saltimbocca, Saltimbocca, Saltimbocca

# Name a Japanese dish
Sushi, Ramen, Tempura, Teriyaki, Udon, Soba, Tonkatsu, Yakitori, Okonomiyaki, Takoyaki, Miso Soup, Sashimi, Gyoza, Katsu Curry, Donburi, Unagi, Chirashi, Onigiri, Karaage, Sukiyaki, Shabu Shabu, Yakisoba, Okonomiyaki, Taiyaki, Dorayaki, Mochi, Matcha, Bento, Tamagoyaki, Chawanmushi, Nikujaga, Oden, Nabemono, Kaiseki, Kaiseki Ryori, Hitsumabushi, Hitsumabushi, Unadon, Tendon, Katsudon, Oyakodon, Gyudon, Tekkadon, Chirashi Bowl, California Roll, Dragon Roll, Rainbow Roll, Spicy Tuna, Salmon Nigiri, Tuna Nigiri, Tamago, Inari, Futomaki, Hosomaki, Temaki

# Name an Indian dish
Butter Chicken, Chicken Tikka Masala, Biryani, Samosa, Naan, Tandoori Chicken, Palak Paneer, Dal, Chana Masala, Rogan Josh, Vindaloo, Korma, Saag, Aloo Gobi, Pakora, Dosa, Idli, Vada, Uttapam, Sambar, Rasam, Chapati, Roti, Paratha, Puri, Bhatura, Chole, Rajma, Kadhi, Paneer Tikka, Malai Kofta, Dum Aloo, Baingan Bharta, Aloo Matar, Pav Bhaji, Pani Puri, Bhel Puri, Sev Puri, Dhokla, Khandvi, Thepla, Undhiyu, Hyderabadi Biryani, Lucknowi Biryani, Haleem, Nihari, Seekh Kebab, Galouti Kebab, Gulab Jamun, Jalebi, Rasgulla, Rasmalai, Kheer, Ladoo, Barfi, Halwa, Kulfi, Falooda, Masala Chai, Lassi, Mango Lassi

# Name a Chinese dish
Kung Pao Chicken, Sweet and Sour Pork, Fried Rice, Chow Mein, Dumplings, Spring Rolls, Peking Duck, Mapo Tofu, Dim Sum, Wonton, Hot Pot, Char Siu, Lo Mein, Egg Drop Soup, Hot and Sour Soup, General Tso's Chicken, Orange Chicken, Sesame Chicken, Beef and Broccoli, Mongolian Beef, Egg Foo Young, Crab Rangoon, Potstickers, Xiaolongbao, Bao, Char Siu Bao, Har Gow, Siu Mai, Turnip Cake, Congee, Jianbing, Scallion Pancake, Dan Dan Noodles, Zha Jiang Mian, Biang Biang Noodles, Lanzhou Beef Noodles, Twice Cooked Pork, Yu Xiang Pork, Fish Fragrant Eggplant, Dry Fried Green Beans, Salt and Pepper Shrimp, Salt and Pepper Squid, Honey Walnut Shrimp, Walnut Shrimp, Chow Fun, Beef Chow Fun, Singapore Noodles, Ants Climbing a Tree, Buddha Jumps Over the Wall, Beggar's Chicken, Lion's Head Meatballs, Dongpo Pork, Xiaolongbao, Shengjianbao, Guotie, Jiaozi, Huntun

# Name a Thai dish
Pad Thai, Tom Yum, Green Curry, Red Curry, Massaman, Pad See Ew, Som Tam, Tom Kha, Larb, Satay, Pad Kra Pao, Drunken Noodles, Khao Soi, Mango Sticky Rice, Thai Iced Tea, Panang Curry, Yellow Curry, Jungle Curry, Gaeng Keow Wan, Gaeng Phed, Gaeng Massaman, Pad Kee Mao, Pad See Ew, Rad Na, Khao Pad, Khao Man Gai, Gai Yang, Moo Ping, Boat Noodles, Boat Noodle Soup, Yen Ta Fo, Kuay Teow, Pad Woon Sen, Yum Woon Sen, Yum Nua, Larb Gai, Nam Tok, Sai Ua, Tod Mun Pla, Pla Pao, Pla Rad Prik, Hor Mok, Gaeng Som, Gaeng Liang, Tom Saap, Nam Prik, Miang Kham, Khanom Chan, Khanom Buang, Roti, Thai Tea, Cha Yen, Oliang

# Name a French dish
Croissant, Baguette, Coq au Vin, Bouillabaisse, Ratatouille, Crepe, Quiche, Escargot, Foie Gras, Beef Bourguignon, Croque Monsieur, Croque Madame, Souffle, Creme Brulee, Macaron, Eclair, Tarte Tatin, Cassoulet, Confit, Duck Confit, Steak Frites, Moules Frites, French Onion Soup, Nicoise Salad, Salade Nicoise, Pot au Feu, Blanquette, Blanquette de Veau, Coq Au Vin, Bouef Bourguignon, Tartiflette, Raclette, Fondue, Aligot, Gratin Dauphinois, Potatoes Dauphinoise, Gougeres, Madeleines, Canelé, Kouign Amann, Pain au Chocolat, Religieuse, Paris Brest, Opera Cake, Mille Feuille, Saint Honore, Profiterole, Ile Flottante, Clafoutis, Far Breton, Galette, Socca, Pissaladiere, Tapenade, Anchoiade, Brandade, Pissaladière

# Name a snack food
Potato Chips, Pretzels, Popcorn, Nachos, Trail Mix, Granola Bar, Fruit Snacks, Goldfish, Cheetos, Doritos, Pringles, Ruffles, Lays, Sun Chips, Fritos, Cheez Its, Triscuits, Wheat Thins, Ritz, Oreos, Chips Ahoy, Nutter Butter, Animal Crackers, Graham Crackers, Rice Cakes, Beef Jerky, Slim Jim, Nuts, Peanuts, Cashews, Almonds, Pistachios, Mixed Nuts, Crackers, Cheese Puffs, Pork Rinds, Combos, Bugles, Funyuns, Takis, Hot Cheetos, Takis Fuego, Pirate's Booty, Skinny Pop, Smartfood, Act II, Orville Redenbacher, Combos, Combos, Combos

# Name a cookie
Chocolate Chip, Oreo, Sugar Cookie, Snickerdoodle, Peanut Butter Cookie, Oatmeal Raisin, Gingerbread, Macaron, Biscotti, Shortbread, Fortune Cookie, Macaroon, Thumbprint, Linzer, Whoopie Pie, Molasses Cookie, Gingersnap, Wafer, Pizzelle, Madeleines, Palmiers, Rugelach, Hamantaschen, Alfajor, Stroopwafel, Speculoos, Digestive, Hobnob, Jammie Dodger, Bourbon, Custard Cream, Party Ring, Nice, Garibaldi, Fig Roll, Fig Newton, Nutter Butter, Milano, Chessmen, Pepperidge Farm, Famous Amos, Tate's, Mrs Fields, Girl Scout Thin Mint, Samoas, Tagalong, Do Si Do, Trefoil, Lemonade, S'more, Animal Cracker

# Name a pie
Apple Pie, Pumpkin Pie, Cherry Pie, Pecan Pie, Key Lime Pie, Banana Cream Pie, Lemon Meringue, Blueberry Pie, Peach Pie, Shepherd's Pie, Chicken Pot Pie, Meat Pie, Cottage Pie, Fish Pie, Tourtiere, Shoofly Pie, Chess Pie, Buttermilk Pie, Sweet Potato Pie, Mississippi Mud Pie, Boston Cream Pie, Coconut Cream Pie, Chocolate Cream Pie, Strawberry Rhubarb Pie, Mixed Berry Pie, Blackberry Pie, Raspberry Pie, mince pie, Mince Pie, Pork Pie, Steak and Kidney Pie, Cornish Pasty, Empanada, Spanakopita, Tourtière, Tourtiere, Buko Pie, Egg Pie, Buko, Buko Pandan, Vinegar Pie, Transparent Pie, Sugar Cream Pie, Hoosier Pie, Derby Pie, Chess, Chess Pie

# Name a nut
Almond, Walnut, Pecan, Cashew, Pistachio, Peanut, Hazelnut, Macadamia, Brazil Nut, Pine Nut, Chestnut, Hickory Nut, Beechnut, Acorn, Kola Nut, Candlenut, Ginkgo Nut, Water Caltrop, Tiger Nut, Paradise Nut, Pili Nut, Mongongo, Yeheb, Breadnut, Chilean Hazel, Yellow Walnut, Heartnut, Butternut, Black Walnut, English Walnut, Filbert, Cobnut, Barcelona Nut, Marcona Almond, Valencia Almond, Nonpareil, Carmel Almond, Mission Almond, Peerless Almond, Texas Pecan, Pawnee Pecan, Desirable Pecan, Sioux Pecan, Stuart Pecan

# Name a bean or legume
Black Bean, Kidney Bean, Pinto Bean, Chickpea, Lentil, Navy Bean, Lima Bean, Cannellini, Great Northern, Black Eyed Pea, Split Pea, Green Pea, Soybean, Edamame, Fava Bean, Mung Bean, Adzuki, Cranberry Bean, Borlotti, Butter Bean, Flageolet, Gigante, Lupini, Peanut, Tamarind, Carob, Green Bean, Wax Bean, Runner Bean, Yardlong Bean, Winged Bean, Hyacinth Bean, Moth Bean, Rice Bean, Tepary Bean, Scarlet Runner, Anasazi Bean, Appaloosa Bean, Jacob's Cattle, Calypso Bean, Christmas Lima, Fordhook Lima, Baby Lima, French Lentil, Red Lentil, Brown Lentil, Green Lentil, Black Lentil, Beluga Lentil, Puy Lentil

# Name a mushroom
Button Mushroom, Portobello, Shiitake, Cremini, Oyster Mushroom, Chanterelle, Porcini, Morel, Enoki, Maitake, Lion's Mane, King Oyster, Beech Mushroom, Wood Ear, Straw Mushroom, Truffle, Black Truffle, White Truffle, Lobster Mushroom, Hedgehog Mushroom, Chicken of the Woods, Hen of the Woods, Cauliflower Mushroom, Matsutake, Candy Cap, Blewit, Parasol, Puffball, Giant Puffball, Shaggy Mane, Ink Cap, Destroying Angel, Death Cap, Fly Agaric, Liberty Cap, Reishi, Chaga, Turkey Tail, Cordyceps, Caterpillar Fungus, Birch Bolete, Slippery Jack, Penny Bun, Horn of Plenty, Black Trumpet, Yellowfoot, Winter Chanterelle, Pied de Mouton, Nameko, Buna Shimeji, Buna-shimeji

# Name a salad
Caesar Salad, Garden Salad, Cobb Salad, Greek Salad, Caprese, Nicoise, Waldorf, Chef Salad, Taco Salad, Pasta Salad, Potato Salad, Coleslaw, Fruit Salad, Spinach Salad, Kale Salad, Arugula Salad, Wedge Salad, Chopped Salad, Fattoush, Tabbouleh, Panzanella, Olivier, Russian Salad, Niçoise, Nicoise Salad, Larb Salad, Som Tam, Gado Gado, Karedok, Urap, Kerabu, Yam, Yum Woon Sen, Nam Khao, Larb, Chicken Salad, Tuna Salad, Egg Salad, Ham Salad, Macaroni Salad, Three Bean Salad, Bean Salad, Corn Salad, Cucumber Salad, Tomato Salad, Beet Salad, Carrot Salad, Broccoli Salad, Quinoa Salad, Farro Salad, Couscous Salad, Orzo Salad

# Name an insect
Ant, Bee, Butterfly, Mosquito, Fly, Beetle, Spider, Wasp, Dragonfly, Grasshopper, Cricket, Ladybug, Moth, Cockroach, Termite, Flea, Tick, Caterpillar, Firefly, Praying Mantis, Cicada, Aphid, Gnat, Hornet, Yellowjacket, Bumblebee, Honeybee, Carpenter Bee, Mason Bee, Sweat Bee, Leafcutter Ant, Fire Ant, Carpenter Ant, Army Ant, Bullet Ant, Monarch, Swallowtail, Painted Lady, Luna Moth, Atlas Moth, Death's Head Hawkmoth, Walking Stick, Stick Insect, Leaf Insect, Earwig, Silverfish, Mayfly, Damselfly, Stonefly, Caddisfly, Lacewing, Dobsonfly, Scorpionfly, Hangingfly, Flea Beetle, Dung Beetle, Stag Beetle, Rhinoceros Beetle, Hercules Beetle, Goliath Beetle, Click Beetle, Firefly Beetle, Weevil, Boll Weevil, Japanese Beetle, Colorado Potato Beetle, Ladybird, Assassin Bug, Stink Bug, Shield Bug, Water Strider, Backswimmer, Giant Water Bug, Bedbug, Louse, Botfly, Horsefly, Deerfly, Tsetse Fly, Fruit Fly, Housefly, Blowfly, Hoverfly, Crane Fly, Midge, No See Um, Sandfly, Black Fly

# Name a reptile or amphibian
Snake, Lizard, Turtle, Crocodile, Alligator, Frog, Toad, Salamander, Newt, Iguana, Gecko, Chameleon, Komodo Dragon, Cobra, Python, Rattlesnake, Anaconda, Boa, Viper, Mamba, Taipan, Adder, Garter Snake, Corn Snake, King Snake, Milk Snake, Ball Python, Reticulated Python, Green Anaconda, Caiman, Gharial, Croc, Tortoise, Sea Turtle, Snapping Turtle, Box Turtle, Painted Turtle, Softshell Turtle, Leatherback, Green Sea Turtle, Hawksbill, Loggerhead, Terrapin, Skink, Monitor Lizard, Gila Monster, Beaded Lizard, Basilisk, Anole, Horned Lizard, Thorny Devil, Frilled Lizard, Blue Tongue Skink, Slow Worm, Glass Lizard, Axolotl, Hellbender, Mudpuppy, Olm, Caecilian, Tree Frog, Poison Dart Frog, Bullfrog, Leopard Frog, Wood Frog, Spring Peeper, Toad, Cane Toad, Surinam Toad, Fire Salamander, Tiger Salamander, Spotted Salamander, Red Eft, Newt, Eastern Newt

# Name a farm animal
Cow, Pig, Chicken, Horse, Sheep, Goat, Duck, Turkey, Donkey, Mule, Goose, Rabbit, Llama, Alpaca, Ox, Bull, Calf, Lamb, Piglet, Hen, Rooster, Chick, Foal, Pony, Yak, Water Buffalo, Zebu, Banteng, Gayal, Camel, Dromedary, Bactrian Camel, Guinea Fowl, Quail, Pheasant, Peacock, Emu, Ostrich, Pigeon, Dove, Honeybee, Silkworm, Guinea Pig, Ferret, Cat, Dog, Barn Cat, Working Dog, Sheepdog, Border Collie, Highland Cattle, Angus, Hereford, Holstein, Jersey Cow, Guernsey, Ayrshire, Brahman, Texas Longhorn, Charolais, Limousin, Simmental, Berkshire Pig, Yorkshire Pig, Duroc, Hampshire Pig, Landrace, Merino, Suffolk Sheep, Dorset, Hampshire Sheep, Boer Goat, Nubian Goat, Alpine Goat, Saanen, Angora Goat, Cashmere Goat, Rhode Island Red, Leghorn, Plymouth Rock, Orpington, Sussex Chicken, Pekin Duck, Muscovy Duck, Embden Goose, Toulouse Goose

# Name a sea creature
Whale, Dolphin, Shark, Octopus, Squid, Jellyfish, Starfish, Seahorse, Crab, Lobster, Clam, Oyster, Seal, Walrus, Manatee, Stingray, Eel, Sea Turtle, Coral, Anemone, Sea Urchin, Sea Cucumber, Nautilus, Cuttlefish, Manta Ray, Orca, Humpback Whale, Blue Whale, Sperm Whale, Narwhal, Beluga, Porpoise, Sea Lion, Sea Otter, Dugong, Barracuda, Swordfish, Marlin, Tuna, Salmon, Clownfish, Angelfish, Pufferfish, Lionfish, Moray Eel, Electric Eel, Grouper, Snapper, Flounder, Halibut, Cod, Haddock, Anchovy, Sardine, Herring, Mackerel, Krill, Plankton, Copepod, Barnacle, Mussel, Scallop, Abalone, Conch, Limpet, Whelk, Periwinkle, Shrimp, Prawn, Crayfish, King Crab, Horseshoe Crab, Hermit Crab, Fiddler Crab, Coconut Crab, Giant Squid, Colossal Squid, Vampire Squid, Dumbo Octopus, Blue Ringed Octopus, Portuguese Man o War, Box Jellyfish, Moon Jelly, Comb Jelly, Sea Pen, Sea Fan, Brittle Star, Basket Star, Feather Star, Sea Lily, Lancelet, Hagfish, Lamprey, Coelacanth, Oarfish, Sunfish, Mola Mola, Leafy Sea Dragon, Weedy Sea Dragon, Frogfish, Anglerfish, Gulper Eel, Viperfish, Fangtooth, Blobfish, Dumbo Octopus

# Name a bear or big mammal
Grizzly, Polar Bear, Black Bear, Panda, Sun Bear, Sloth Bear, Spectacled Bear, Brown Bear, Kodiak, Spirit Bear, Moon Bear, Asiatic Black Bear, Elephant, African Elephant, Asian Elephant, Rhinoceros, Hippopotamus, Giraffe, Zebra, Wildebeest, Buffalo, Bison, Moose, Elk, Caribou, Reindeer, Camel, Llama, Gorilla, Chimpanzee, Orangutan, Bonobo, Lion, Tiger, Leopard, Jaguar, Cheetah, Wolf, Coyote, Hyena, Kangaroo, Koala, Wombat, Platypus, Walrus, Seal, Manatee, Dugong, Whale, Orca, Dolphin, Okapi, Tapir, Aardvark, Pangolin, Anteater, Sloth, Armadillo, Capybara, Beaver, Otter, Badger, Wolverine, Lynx, Cougar, Snow Leopard, Clouded Leopard

# Name a whale dolphin or seal
Blue Whale, Humpback Whale, Sperm Whale, Orca, Killer Whale, Beluga, Narwhal, Gray Whale, Right Whale, Bowhead, Fin Whale, Sei Whale, Minke Whale, Bryde's Whale, Pilot Whale, False Killer Whale, Melon Headed Whale, Pygmy Sperm Whale, Dwarf Sperm Whale, Beaked Whale, Cuvier's Beaked Whale, Bottlenose Dolphin, Spinner Dolphin, Common Dolphin, Risso's Dolphin, Spotted Dolphin, Striped Dolphin, Hector's Dolphin, Maui Dolphin, Amazon River Dolphin, Ganges River Dolphin, Indus River Dolphin, Yangtze River Dolphin, Baiji, Vaquita, Harbor Porpoise, Dall's Porpoise, Finless Porpoise, Harbor Seal, Grey Seal, Harp Seal, Leopard Seal, Weddell Seal, Elephant Seal, Monk Seal, Fur Seal, Sea Lion, California Sea Lion, Steller Sea Lion, Walrus, Sea Otter, Manatee, Dugong

# Name a penguin or seabird
Emperor Penguin, King Penguin, Adelie Penguin, Gentoo Penguin, Chinstrap Penguin, Macaroni Penguin, Rockhopper Penguin, Little Penguin, Fairy Penguin, Yellow Eyed Penguin, Fiordland Penguin, Snares Penguin, Erect Crested Penguin, Royal Penguin, Magellanic Penguin, Humboldt Penguin, Galapagos Penguin, African Penguin, Albatross, Wandering Albatross, Petrel, Shearwater, Storm Petrel, Diving Petrel, Pelican, Gannet, Booby, Cormorant, Shag, Frigatebird, Tropicbird, Skua, Jaeger, Gull, Tern, Skimmer, Auk, Murre, Puffin, Guillemot, Razorbill, Dovekie, Puffin, Atlantic Puffin, Horned Puffin, Tufted Puffin, Rhinoceros Auklet, Cassin's Auklet, Ancient Murrelet, Marbled Murrelet, Kittiwake, Fulmar, Noddy, Anhinga, Loon, Grebe

# Name a snake
Cobra, Python, Rattlesnake, Anaconda, Boa Constrictor, Viper, Mamba, Taipan, Adder, Garter Snake, Corn Snake, King Snake, Milk Snake, Ball Python, Reticulated Python, Green Anaconda, Copperhead, Cottonmouth, Water Moccasin, Coral Snake, Sea Snake, Krait, Boomslang, Bushmaster, Fer de Lance, Sidewinder, Diamondback, Timber Rattlesnake, Massasauga, Hognose, Gopher Snake, Rat Snake, Indigo Snake, Pine Snake, Bullsnake, Ribbon Snake, Garter, Grass Snake, Smooth Snake, Aesculapian Snake, King Cobra, Inland Taipan, Black Mamba, Green Mamba, Gaboon Viper, Puff Adder, Russell's Viper, Saw Scaled Viper, Death Adder, Tiger Snake, Brown Snake, Taipan, taipan, taipan

# Name a butterfly or moth
Monarch, Swallowtail, Painted Lady, Morpho, Owl Butterfly, Glasswing, Birdwing, Queen Alexandra's Birdwing, Cabbage White, Red Admiral, Painted Lady, Buckeye, Viceroy, Mourning Cloak, Comma, Question Mark, Skipper, Hairstreak, Blue, Copper, Fritillary, Checkerspot, Crescent, Metalmark,irstreak,irstreak,irstreak, Luna Moth, Atlas Moth, Cecropia, Polyphemus, Io Moth, Promethea, Imperial Moth, Rosy Maple Moth, Death's Head Hawkmoth, Hummingbird Hawk Moth, Sphinx Moth, Tomato Hornworm, Tobacco Hornworm, Gypsy Moth, Spongy Moth, Silkworm, Clothes Moth, Pantry Moth, Codling Moth, Cabbage Looper, Armyworm, Cutworm, Bagworm, Tent Caterpillar, Woolly Bear, Isabella Tiger Moth, Garden Tiger, Cinnabar Moth, Magpie Moth, Peppered Moth, Oak Beauty, Brimstone Moth

# Name a philosopher
Socrates, Plato, Aristotle, Confucius, Descartes, Kant, Nietzsche, Marx, Locke, Hume, Hegel, Kierkegaard, Sartre, Camus, Wittgenstein, Russell, Aquinas, Augustine, Spinoza, Leibniz, Hobbes, Rousseau, Voltaire, Mill, Bentham, Schopenhauer, Heidegger, Foucault, Derrida, Dewey, James, Peirce, Emerson, Thoreau, Bacon, Berkeley, Pascal, Montaigne, Machiavelli, Cicero, Seneca, Epictetus, Marcus Aurelius, Epicurus, Diogenes, Heraclitus, Parmenides, Pythagoras, Democritus, Anaximander, Thales, Plotinus, Averroes, Avicenna, Maimonides, Al Farabi, Zhu Xi, Mencius, Laozi, Zhuangzi, Mozi, Han Feizi, Xunzi, Buddha, Nagarjuna, Shankara, Ramanuja, Arendt, Beauvoir, Butler, Rawls, Nozick, Singer, Chomsky, Habermas, Adorno, Benjamin, Arendt

# Name an inventor or engineer
Thomas Edison, Nikola Tesla, Alexander Graham Bell, Wright Brothers, Henry Ford, Steve Jobs, Steve Wozniak, Bill Gates, Ada Lovelace, Alan Turing, Tim Berners Lee, Johannes Gutenberg, James Watt, George Stephenson, Isambard Kingdom Brunel, Benjamin Franklin, Leonardo da Vinci, Archimedes, Galileo, Isaac Newton, Marie Curie, Louis Pasteur, Alexander Fleming, Jonas Salk, Guglielmo Marconi, Samuel Morse, Eli Whitney, Cyrus McCormick, Robert Fulton, George Eastman, Edwin Land, Chester Carlson, Philo Farnsworth, John Logie Baird, Lee De Forest, Jack Kilby, Robert Noyce, Gordon Moore, Vint Cerf, Bob Kahn, Dennis Ritchie, Ken Thompson, Linus Torvalds, Grace Hopper, Hedy Lamarr, Stephanie Kwolek, Garrett Morgan, George Washington Carver, Madam C J Walker, Elijah McCoy, Granville Woods, Lewis Latimer, Otis Boykin, Mark Dean, Lonnie Johnson, Dean Kamen, Elon Musk, Jeff Bezos, James Dyson, Buckminster Fuller, Frank Lloyd Wright, Fazlur Khan, Gustave Eiffel

# Name a classical composer
Mozart, Beethoven, Bach, Chopin, Tchaikovsky, Handel, Vivaldi, Brahms, Schubert, Haydn, Debussy, Wagner, Verdi, Puccini, Mahler, Strauss, Rachmaninoff, Liszt, Schumann, Mendelssohn, Dvorak, Sibelius, Grieg, Elgar, Holst, Britten, Vaughan Williams, Copland, Gershwin, Bernstein, Barber, Ives, Glass, Reich, Adams, Stravinsky, Schoenberg, Berg, Webern, Bartok, Kodaly, Prokofiev, Shostakovich, Rimsky Korsakov, Mussorgsky, Borodin, Glinka, Smetana, Janacek, Bartók, Ravel, Saint Saens, Faure, Bizet, Offenbach, Gounod, Berlioz, Franck, Satie, Poulenc, Milhaud, Messiaen, Boulez, Stockhausen, Cage, Feldman, Ligeti, Penderecki, Gorecki, Part, Tavener, Whitacre, Lauridsen, Zimmer, Williams, Morricone, Herrmann, Steiner, Korngold, Newman, Elfman, Shore, Giacchino, Desplat

# Name a painter
Leonardo da Vinci, Michelangelo, Raphael, Picasso, Van Gogh, Monet, Rembrandt, Da Vinci, Warhol, Dali, Kahlo, Pollock, Matisse, Cezanne, Renoir, Degas, Manet, Gauguin, Seurat, Toulouse Lautrec, Klimt, Munch, Kandinsky, Klee, Mondrian, Malevich, Magritte, Ernst, Miro, Chagall, Hopper, O Keeffe, Rockwell, Basquiat, Haring, Lichtenstein, Johns, Rauschenberg, Rothko, Newman, de Kooning, Still, Motherwell, Frankenthaler, Louis, Noland, Stella, Close, Freud, Bacon, Hockney, Riley, Hirst, Emin, Koons, Banksy, Botticelli, Titian, Tintoretto, Veronese, Caravaggio, Bernini, Rubens, Van Dyck, Vermeer, Hals, Velazquez, El Greco, Goya, Turner, Constable, Gainsborough, Reynolds, Blake, Friedrich, Delacroix, Ingres, Courbet, Millet, Whistler, Sargent, Homer, Eakins, Cassatt, Copley, Stuart, Peale, Trumbull, West, Church, Bierstadt, Cole, Durand, Kensett

# Name an explorer
Christopher Columbus, Marco Polo, Vasco da Gama, Ferdinand Magellan, James Cook, Hernan Cortes, Francisco Pizarro, Amerigo Vespucci, John Cabot, Henry Hudson, Samuel de Champlain, Jacques Cartier, Robert La Salle, Lewis and Clark, Meriwether Lewis, William Clark, Zebulon Pike, John C Fremont, Daniel Boone, Davy Crockett, Kit Carson, Jedediah Smith, Jim Bridger, Sacagawea, Ibn Battuta, Zheng He, Xuanzang, Faxian, Zhang Qian, Roald Amundsen, Robert Scott, Ernest Shackleton, Robert Peary, Matthew Henson, Richard Byrd, Edmund Hillary, Tenzing Norgay, Neil Armstrong, Buzz Aldrin, Yuri Gagarin, Valentina Tereshkova, Sally Ride, Mae Jemison, Jacques Cousteau, Sylvia Earle, Thor Heyerdahl, David Livingstone, Henry Morton Stanley, Mungo Park, Richard Burton, John Speke, Samuel Baker, Mary Kingsley, Gertrude Bell, Freya Stark, Isabella Bird, Jeanne Baret, Matthew Flinders, Abel Tasman, Willem Janszoon, Vitus Bering, Alexander Mackenzie, Simon Fraser, David Thompson, Alexander von Humboldt, Charles Darwin, Alfred Russel Wallace, John Wesley Powell, John Muir

# Name a Greek hero or figure
Heracles=Hercules, Achilles, Odysseus, Theseus, Perseus, Jason, Hector, Paris, Helen, Agamemnon, Menelaus, Ajax, Patroclus, Aeneas, Orpheus, Eurydice, Icarus, Daedalus, Bellerophon, Cadmus, Oedipus, Antigone, Electra, Orestes, Medea, Circe, Calypso, Penelope, Telemachus, Nestor, Priam, Hecuba, Cassandra, Andromache, Atalanta, Hippolyta, Penthesilea, Meleager, Atalanta, Castor, Pollux, Castor and Pollux, Europa, Io, Danae, Andromeda, Ariadne, Phaedra, Medusa, Pandora, Prometheus, Epimetheus, Atlas, Sisyphus, Tantalus, Ixion, Narcissus, Echo, Pygmalion, Galatea, Midas, Arachne, Niobe, Leto, Tiresias, Chiron, Asclepius, Hippocrates, Homer, Hesiod, Sappho, Pindar, Sophocles, Euripides, Aeschylus, Aristophanes, Herodotus, Thucydides, Plato, Aristotle, Socrates, Alexander, Leonidas, Themistocles, Pericles, Solon, Lycurgus, Pythagoras, Archimedes, Euclid, Hippocrates

# Name a Star Wars character
Luke Skywalker, Darth Vader, Princess Leia, Han Solo, Yoda, Obi Wan Kenobi, Chewbacca, R2 D2, C 3PO, Emperor Palpatine, Darth Maul, Count Dooku, General Grievous, Boba Fett, Jango Fett, Mace Windu, Qui Gon Jinn, Padme Amidala, Anakin Skywalker, Rey, Finn, Poe Dameron, Kylo Ren, BB 8, Maz Kanata, Snoke, Captain Phasma, Rose Tico, Lando Calrissian, Admiral Ackbar, Wedge Antilles, Jabba the Hutt, Greedo, Bossk, IG 88, Dengar, Bib Fortuna, Salacious Crumb, Wicket, Ewoks, Jar Jar Binks, Boss Nass, Sebulba, Watto, Dexter Jettster, Ahsoka Tano, Asajj Ventress, Savage Opress, Cad Bane, Hondo Ohnaka, Saw Gerrera, Cassian Andor, Jyn Erso, K 2SO, Chirrut Imwe, Baze Malbus, Galen Erso, Orson Krennic, Grand Moff Tarkin, Admiral Piett, Moff Gideon, Grogu, The Mandalorian, Din Djarin, Bo Katan, Ahsoka, Sabine Wren, Hera Syndulla, Ezra Bridger, Kanan Jarrus, Zeb, Chopper, Thrawn, Mara Jade, Kyle Katarn

# Name a Nintendo character
Mario, Luigi, Peach, Bowser, Yoshi, Toad, Daisy, Rosalina, Wario, Waluigi, Donkey Kong, Diddy Kong, Dixie Kong, King K Rool, Link, Zelda, Ganondorf, Ganon, Impa, Midna, Epona, Samus, Ridley, Kirby, Meta Knight, King Dedede, Pikachu, Charizard, Mewtwo, Eevee, Jigglypuff, Lucario, Greninja, Incineroar, Fox McCloud, Falco, Wolf, Captain Falcon, Ness, Lucas, Marth, Ike, Roy, Chrom, Robin, Lucina, Corrin, Byleth, Pit, Palutena, Dark Pit, Olimar, Villager, Isabelle, Tom Nook, K K Slider, Inkling, Octoling, Callie, Marie, Pearl, Marina, Shulk, Pyra, Mythra, Sephiroth, Cloud, Snake, Sonic, Pac Man, Mega Man, Ryu, Ken, Little Mac, Duck Hunt, Mr Game and Watch, Ice Climbers, Pokemon Trainer, Red, Leaf, Wii Fit Trainer, Mii, ROB, Duck Hunt Dog, Dark Samus, Ridley, King Dedede, Meta Knight, Bandana Waddle Dee

# Name a Disney character
Mickey Mouse, Minnie Mouse, Donald Duck, Daisy Duck, Goofy, Pluto, Chip, Dale, Scrooge McDuck, Huey, Dewey, Louie, Pete, Clarabelle, Horace Horsecollar, Oswald, Snow White, Cinderella, Aurora, Ariel, Belle, Jasmine, Pocahontas, Mulan, Tiana, Rapunzel, Merida, Moana, Elsa, Anna, Olaf, Kristoff, Sven, Simba, Nala, Mufasa, Scar, Timon, Pumbaa, Rafiki, Zazu, Aladdin, Genie, Jafar, Abu, Iago, Jasmine, Rajah, Beast, Gaston, Lumiere, Cogsworth, Mrs Potts, Chip Potts, Pinocchio, Jiminy Cricket, Geppetto, Dumbo, Bambi, Thumper, Flower, Faline, Peter Pan, Tinker Bell, Captain Hook, Wendy, Alice, Mad Hatter, Cheshire Cat, Queen of Hearts, White Rabbit, Maleficent, Cruella de Vil, Ursula, Lady Tremaine, Evil Queen, Mother Gothel, Hans, Maui, Heihei, Pua, Stitch, Lilo, Nani, Jumba, Pleakley, Baymax, Hiro, Wasabi, Honey Lemon, Go Go, Fred, Judy Hopps, Nick Wilde, Flash, Chief Bogo, Mr Incredible, Elastigirl, Violet, Dash, Jack Jack, Frozone, Woody, Buzz Lightyear, Jessie, Rex, Hamm, Mr Potato Head, Slinky, Bo Peep, Forky

# Name a US founding figure
George Washington, John Adams, Thomas Jefferson, James Madison, Alexander Hamilton, Benjamin Franklin, John Jay, John Hancock, Samuel Adams, Patrick Henry, Paul Revere, Thomas Paine, James Monroe, John Marshall, Aaron Burr, John Dickinson, Roger Sherman, Gouverneur Morris, Charles Pinckney, Edmund Randolph, George Mason, George Wythe, Richard Henry Lee, Francis Lightfoot Lee, Caesar Rodney, Button Gwinnett, Lyman Hall, George Walton, William Whipple, Josiah Bartlett, Matthew Thornton, Stephen Hopkins, William Ellery, Lewis Morris, Philip Livingston, Francis Lewis, William Floyd, Richard Stockton, John Witherspoon, Francis Hopkinson, John Hart, Abraham Clark, Robert Morris, Benjamin Rush, James Wilson, George Clymer, George Ross, Caesar Rodney, Thomas McKean, George Read, Samuel Chase, William Paca, Thomas Stone, Charles Carroll, Carter Braxton, Benjamin Harrison, Thomas Nelson, Francis Lightfoot Lee, Richard Henry Lee, Thomas Jefferson, George Wythe

# Name a civil rights leader
Martin Luther King Jr, Rosa Parks, Malcolm X, Harriet Tubman, Frederick Douglass, Sojourner Truth, W E B Du Bois, Booker T Washington, Thurgood Marshall, John Lewis, Jesse Jackson, Angela Davis, Bayard Rustin, Medgar Evers, Fannie Lou Hamer, Ella Baker, Stokely Carmichael, Huey Newton, Bobby Seale, Fred Hampton, A Philip Randolph, James Farmer, Roy Wilkins, Whitney Young, Dorothy Height, Mary McLeod Bethune, Ida B Wells, Marcus Garvey, Coretta Scott King, Ralph Abernathy, Andrew Young, Julian Bond, Diane Nash, James Meredith, Daisy Bates, Claudette Colvin, Ruby Bridges, Elizabeth Eckford, Minnijean Brown, Ernest Green, Gloria Ray, Thelma Mothershed, Melba Pattillo, Carlotta Walls, Terrence Roberts, Jefferson Thomas, Gandhi, Nelson Mandela, Desmond Tutu, Steve Biko, Walter Sisulu, Oliver Tambo, Winnie Mandela, Cesar Chavez, Dolores Huerta, Harvey Milk, Gloria Steinem, Betty Friedan, Susan B Anthony, Elizabeth Cady Stanton, Sojourner Truth, Alice Paul, Lucretia Mott

# Name a physicist
Isaac Newton, Albert Einstein, Galileo, Niels Bohr, Marie Curie, Richard Feynman, Stephen Hawking, Max Planck, Werner Heisenberg, Erwin Schrodinger, Paul Dirac, Enrico Fermi, Robert Oppenheimer, Ernest Rutherford, James Clerk Maxwell, Michael Faraday, Nikola Tesla, J J Thomson, Wilhelm Rontgen, Henri Becquerel, Lise Meitner, Otto Hahn, Wolfgang Pauli, Louis de Broglie, Satyendra Nath Bose, C V Raman, Hideki Yukawa, Chen Ning Yang, Tsung Dao Lee, Murray Gell Mann, Steven Weinberg, Abdus Salam, Sheldon Glashow, Peter Higgs, Francois Englert, Vera Rubin, Jocelyn Bell Burnell, Cecilia Payne, Henrietta Swan Leavitt, Annie Jump Cannon, Williamina Fleming, Subrahmanyan Chandrasekhar, Arthur Eddington, Edwin Hubble, Georges Lemaitre, Fred Hoyle, Carl Sagan, Kip Thorne, Rainer Weiss, Barry Barish, Donna Strickland, Andrea Ghez, Roger Penrose, Gerard t Hooft, Frank Wilczek, David Gross, Hugh Everett, John Wheeler, Julian Schwinger, Sin Itiro Tomonaga, Freeman Dyson, Edward Teller, Hans Bethe, John von Neumann, Leo Szilard, Eugene Wigner, Maria Goeppert Mayer, Chien Shiung Wu, Rosalind Franklin is not a physicist wait

# Name a mathematician
Pythagoras, Euclid, Archimedes, Fibonacci, Descartes, Pascal, Fermat, Newton, Leibniz, Euler, Gauss, Riemann, Hilbert, Cantor, Poincare, Ramanujan, Turing, Godel, Noether, Hypatia, Ada Lovelace, Sophie Germain, Emmy Noether, Maryam Mirzakhani, Katherine Johnson, Dorothy Vaughan, Mary Jackson, John Nash, Paul Erdos, Terence Tao, Grigori Perelman, Andrew Wiles, Pierre de Fermat, Blaise Pascal, Rene Descartes, Isaac Newton, Gottfried Leibniz, Leonhard Euler, Carl Friedrich Gauss, Bernhard Riemann, David Hilbert, Georg Cantor, Henri Poincare, Srinivasa Ramanujan, Alan Turing, Kurt Godel, John von Neumann, Norbert Wiener, Claude Shannon, Andrey Kolmogorov, Alexander Grothendieck, Jean Pierre Serre, Pierre Deligne, Enrico Bombieri, Atle Selberg, Klaus Roth, Lars Hormander, Michael Atiyah, Friedrich Hirzebruch, Kunihiko Kodaira, Lars Ahlfors, Jesse Douglas, Laurent Schwartz, Jean Pierre Serre, Klaus Roth, Rene Thom, Stephen Smale, Alan Baker, Heisuke Hironaka, Sergei Novikov, John Thompson, Enrico Bombieri, David Mumford, Pierre Deligne, Charles Fefferman, Gregori Margulis, Daniel Quillen, Alain Connes, William Thurston, Shing Tung Yau, Simon Donaldson, Gerd Faltings, Michael Freedman, Vladimir Drinfeld, Vaughan Jones, Shigefumi Mori, Edward Witten, Jean Bourgain, Pierre Louis Lions, Jean Christophe Yoccoz, Efim Zelmanov, Richard Borcherds, Timothy Gowers, Maxim Kontsevich, Curtis McMullen, Laurent Lafforgue, Vladimir Voevodsky, Grigori Perelman, Terence Tao, Andrei Okounkov, Wendelin Werner, Elon Lindenstrauss, Ngo Bao Chau, Stanislav Smirnov, Cedric Villani, Artur Avila, Manjul Bhargava, Martin Hairer, Maryam Mirzakhani, Alessio Figalli, Peter Scholze, Akshay Venkatesh

# Name an island
Greenland, Madagascar, Borneo, Sumatra, Honshu, Great Britain, Iceland, Ireland, Cuba, Sicily, Sardinia, Corsica, Crete, Cyprus, Jamaica, Hispaniola, Puerto Rico, Taiwan, Hainan, Sri Lanka, Tasmania, New Guinea, Sulawesi, Java, Luzon, Mindanao, Hokkaido, Kyushu, Shikoku, Vancouver Island, Newfoundland, Baffin Island, Victoria Island, Ellesmere, Devon Island, Southampton Island, Long Island, Manhattan, Staten Island, Maui, Oahu, Hawaii, Kauai, Molokai, Lanai, Big Island, Tahiti, Bora Bora, Fiji, Bali, Phuket, Maldives, Seychelles, Mauritius, Reunion, Zanzibar, Madagascar, Tenerife, Gran Canaria, Mallorca, Ibiza, Menorca, Malta, Gozo, Capri, Elba, Isle of Wight, Isle of Man, Jersey, Guernsey, Skye, Lewis, Orkney, Shetland, Faroe Islands, Svalbard, Jan Mayen, Bermuda, Bahamas, Barbados, Aruba, Curacao, Bonaire, Trinidad, Tobago, Galapagos, Easter Island, Pitcairn, Fiji, Samoa, Tonga, Vanuatu, New Caledonia, Solomon Islands, Palau, Guam, Saipan, Wake Island, Midway, Aleutians, Kodiak, Catalina, Nantucket, Martha's Vineyard, Block Island, Key West, Key Largo, Dry Tortugas, Alcatraz, Rikers, Roosevelt Island, Liberty Island, Ellis Island, Governors Island

# Name a lake
Lake Superior, Lake Michigan, Lake Huron, Lake Erie, Lake Ontario, Great Lakes, Lake Baikal, Caspian Sea, Lake Victoria, Lake Tanganyika, Lake Malawi, Lake Chad, Lake Titicaca, Great Salt Lake, Lake Tahoe, Crater Lake, Lake Powell, Lake Mead, Lake Havasu, Lake of the Woods, Lake Champlain, Lake George, Lake Placid, Finger Lakes, Cayuga, Seneca, Oneida, Lake Winnebago, Lake Okeechobee, Lake Pontchartrain, Great Slave Lake, Great Bear Lake, Lake Winnipeg, Lake Athabasca, Lake Nipigon, Lake Nicaragua, Lake Maracaibo, Lake Toba, Lake Biwa, Lake Baikal, Aral Sea, Dead Sea, Sea of Galilee, Lake Geneva, Lake Constance, Lake Como, Lake Garda, Lake Maggiore, Lake Lucerne, Lake Zurich, Lake Balaton, Loch Ness, Loch Lomond, Windermere, Lake District, Lake Victoria, Lake Albert, Lake Edward, Lake Kivu, Lake Turkana, Lake Nasser, Lake Volta, Lake Kariba, Lake Bangweulu, Lake Mweru, Lake Rukwa, Tonle Sap, Qinghai Lake, Poyang, Dongting, Taihu, Hongze, Hulun, Namtso, Qinghai, Issyk Kul, Balkhash, Van, Urmia, Sevan, Ladoga, Onega, Peipus, Saimaa, Vanern, Vattern, Malaren, Inari, Paijanne

# Name a volcano
Vesuvius, Etna, Krakatoa, Mount St Helens, Fuji, Kilimanjaro, Mauna Loa, Mauna Kea, Kilauea, Pinatubo, Tambora, Krakatau, Stromboli, Vulcano, Santorini, Popocatepetl, Colima, Paricutin, Cotopaxi, Chimborazo, Villarrica, Osorno, Llaima, Ruiz, Galeras, Arenal, Poas, Irazu, Pacaya, Fuego, Santa Maria, Santiaguito, Momotombo, Masaya, Soufriere, Pelee, Kick em Jenny, Eyjafjallajokull, Katla, Hekla, Grimsvotn, Askja, Krafla, Laki, Eldfell, Surtsey, Beerenberg, Teide, Pico, Fogo, Nyiragongo, Nyamuragira, Ol Doinyo Lengai, Erta Ale, Dallol, Merapi, Semeru, Bromo, Agung, Rinjani, Tambora, Krakatoa, Toba, Sinabung, Kelud, Taal, Mayon, Pinatubo, Kanlaon, Hibok Hibok, Unzen, Aso, Sakurajima, Asama, Ontake, Bandai, Usu, Tarumae, Komagatake, Fuji, Hakone, Izu Oshima, Miyakejima, Suwanosejima, Ruapehu, Tongariro, Ngauruhoe, White Island, Taranaki, Yasur, Ambrym, Lopevi, Bagana, Ulawun, Rabaul, Tavurvur, Langila, Manam, Kadovar, Ritter, Lamington, Victory, Waiowa, Goropu, Madilogo, Hydrographers, Mount Rainier, Mount Hood, Mount Adams, Mount Baker, Glacier Peak, Mount Shasta, Lassen, Crater Lake, Mount Mazama, Yellowstone, Long Valley, Valles, Katmai, Novarupta, Augustine, Redoubt, Spurr, Iliamna, Shishaldin, Pavlof, Cleveland, Okmok, Bogoslof, Seguam, Great Sitkin, Kanaga, Tanaga, Gareloi, Semisopochnoi

# Name a waterfall
Niagara Falls, Victoria Falls, Angel Falls, Iguazu Falls, Yosemite Falls, Horseshoe Falls, American Falls, Bridalveil Fall, Multnomah Falls, Snoqualmie Falls, Shoshone Falls, Yellowstone Falls, Gullfoss, Dettifoss, Godafoss, Skogafoss, Seljalandsfoss, Gullfoss, Rhine Falls, Krimml, Staubbach, Reichenbach, Trummelbach, Plitvice, Krka, Skradinski Buk, Tugela Falls, Kalambo Falls, Augrabies, Ruacana, Blue Nile Falls, Tis Issat, Murchison Falls, Boyoma Falls, Livingstone Falls, Inga Falls, Kongou Falls, Khone Falls, Ban Gioc, Detian, Huangguoshu, Hukou, Nuorilang, Jiuzhaigou, Huang果树, Jog Falls, Dudhsagar, Athirappilly, Courtallam, Shivanasamudra, Nohkalikai, Seven Sisters, Elephant Falls, Kaieteur Falls, Cuquenan, Salto Angel, Kaieteur, Iguazu, Iguacu, Garganta del Diablo, San Martin, Bossetti, Dos Hermanas, Salto Mbiguá, Paulo Afonso, Iguazu, Sutherland Falls, Browne Falls, Humboldt Falls, Stirling Falls, Bowen Falls, Helena Falls, Wallaman Falls, Wollomombi, Wentworth Falls, Katoomba, Purling Brook, Millaa Millaa, Josephine Falls, Barron Falls, Tully Falls, Millstream, Mitchell Falls, King George Falls, Jim Jim Falls, Twin Falls, Wangi Falls, Florence Falls, Tolmer Falls, Gunlom, Maguk, Edith Falls, Leliyn, Katherine, Nitmiluk, Jim Jim, Twin Falls

# Name a US national park
Yellowstone, Yosemite, Grand Canyon, Zion, Glacier, Grand Teton, Rocky Mountain, Acadia, Olympic, Great Smoky Mountains, Shenandoah, Everglades, Joshua Tree, Death Valley, Sequoia, Kings Canyon, Redwood, Crater Lake, Mount Rainier, North Cascades, Badlands, Arches, Canyonlands, Bryce Canyon, Capitol Reef, Mesa Verde, Petrified Forest, Saguaro, Carlsbad Caverns, Guadalupe Mountains, Big Bend, Hot Springs, Mammoth Cave, Cuyahoga Valley, Indiana Dunes, Isle Royale, Voyageurs, Theodore Roosevelt, Wind Cave, Jewel Cave, Badlands, Gateway Arch, Hot Springs, Congaree, Biscayne, Dry Tortugas, Virgin Islands, Haleakala, Hawaii Volcanoes, Denali, Kenai Fjords, Katmai, Lake Clark, Wrangell St Elias, Gates of the Arctic, Kobuk Valley, Glacier Bay, Kenai, Pinnacles, Channel Islands, Lassen Volcanic, Great Basin, Black Canyon of the Gunnison, Great Sand Dunes, Mesa Verde, White Sands, New River Gorge, Indiana Dunes, Gateway Arch, Cuyahoga Valley

# Name a holiday
Christmas, Halloween, Thanksgiving, Easter, New Year, Valentine's Day, Independence Day, Fourth of July, Memorial Day, Labor Day, Veterans Day, Presidents Day, Martin Luther King Day, Columbus Day, Indigenous Peoples Day, Juneteenth, St Patrick's Day, Cinco de Mayo, Mother's Day, Father's Day, Groundhog Day, April Fools, Mardi Gras, Fat Tuesday, Ash Wednesday, Good Friday, Palm Sunday, Passover, Hanukkah, Rosh Hashanah, Yom Kippur, Ramadan, Eid al Fitr, Eid al Adha, Diwali, Holi, Vesak, Lunar New Year, Chinese New Year, Tet, Songkran, Obon, Day of the Dead, Dia de los Muertos, Guy Fawkes Night, Bonfire Night, Boxing Day, Kwanzaa, Festivus, Earth Day, Arbor Day, Flag Day, Patriot Day, Constitution Day, Tax Day, Pi Day, Star Wars Day, Talk Like a Pirate Day, National Donut Day, Black Friday, Cyber Monday, Small Business Saturday, Super Bowl Sunday, Oktoberfest, Carnival, Holi, Nowruz, Vesak, Wesak, Loy Krathong, Mid Autumn Festival, Moon Festival, Dragon Boat Festival, Qingming, Tomb Sweeping Day, Children's Day, Coming of Age Day, Respect for the Aged Day, Culture Day, Labor Thanksgiving Day, Bastille Day, Canada Day, Australia Day, Waitangi Day, Anzac Day, Boxing Day, St George's Day, St Andrew's Day, St David's Day, Burns Night, Hogmanay, Walpurgis Night, Midsummer, Midsommar, Sankt Hans, Juhannus, Ivan Kupala, Maslenitsa, Victory Day, Defender of the Fatherland Day, International Women's Day, May Day, Labour Day, Whit Monday, Ascension Day, Corpus Christi, Assumption, All Saints Day, All Souls Day, Epiphany, Candlemas, Lammas, Michaelmas, Advent, Epiphany

# Name a religion or belief
Christianity, Islam, Hinduism, Buddhism, Judaism, Sikhism, Taoism, Confucianism, Shinto, Jainism, Zoroastrianism, Bahai, Paganism, Wicca, Druidry, Animism, Shamanism, Ancestor Worship, Atheism, Agnosticism, Humanism, Deism, Pantheism, Unitarianism, Quaker, Mormon, Latter Day Saints, Jehovahs Witness, Seventh Day Adventist, Catholic, Protestant, Orthodox, Anglican, Lutheran, Methodist, Baptist, Presbyterian, Pentecostal, Evangelical, Coptic, Armenian Apostolic, Assyrian, Maronite, Sunni, Shia, Sufi, Ibadi, Ahmadiyya, Theravada, Mahayana, Vajrayana, Zen, Pure Land, Nichiren, Tibetan Buddhism, Vaishnavism, Shaivism, Shaktism, Smartism, Advaita, Dvaita, Vishishtadvaita, Yoga, Tantra, Hare Krishna, ISKCON, Rastafari, Santeria, Vodou, Candomble, Umbanda, Spiritism, Cao Dai, Tenrikyo, Falun Gong, Scientology, Raelism, Discordianism, Pastafarianism, Jediism, Dudeism, Satanism, Thelema, Gnosticism, Manichaeism, Mandaeism, Yazidism, Druze, Samaritan, Karaite, Reconstructionist, Reform Judaism, Conservative Judaism, Orthodox Judaism, Hasidic, Kabbalah

# Name a language
English, Spanish, Mandarin, French, German, Japanese, Korean, Italian, Portuguese, Russian, Arabic, Hindi, Bengali, Urdu, Punjabi, Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam, Thai, Vietnamese, Indonesian, Malay, Filipino, Tagalog, Turkish, Persian, Farsi, Hebrew, Greek, Polish, Dutch, Swedish, Norwegian, Danish, Finnish, Hungarian, Czech, Slovak, Romanian, Bulgarian, Serbian, Croatian, Bosnian, Slovenian, Ukrainian, Belarusian, Lithuanian, Latvian, Estonian, Irish, Welsh, Scottish Gaelic, Basque, Catalan, Galician, Icelandic, Maltese, Albanian, Macedonian, Armenian, Georgian, Azerbaijani, Kazakh, Uzbek, Kyrgyz, Tajik, Turkmen, Mongolian, Tibetan, Nepali, Sinhala, Burmese, Khmer, Lao, Javanese, Sundanese, Cebuano, Ilocano, Hawaiian, Maori, Samoan, Tongan, Fijian, Swahili, Yoruba, Igbo, Hausa, Amharic, Somali, Zulu, Xhosa, Afrikaans, Malagasy, Esperanto, Latin, Sanskrit, Pali, Classical Chinese, Old English, Middle English, Old Norse, Gothic, Akkadian, Sumerian, Egyptian, Coptic, Aramaic, Phoenician, Etruscan, Linear B, Mycenaean Greek, Hittite, Tocharian, Avestan, Old Persian, Pahlavi, Yiddish, Ladino, Judeo Arabic, Romani, Quechua, Guarani, Aymara, Nahuatl, Maya, Inuktitut, Greenlandic, Navajo, Cherokee, Lakota, Ojibwe, Cree, Hawaiian, ASL, American Sign Language, British Sign Language, Auslan

# Name a fairy tale or folk tale
Cinderella, Snow White, Sleeping Beauty, Rapunzel, Hansel and Gretel, Little Red Riding Hood, Beauty and the Beast, The Little Mermaid, Jack and the Beanstalk, Goldilocks, The Three Little Pigs, The Three Bears, Rumpelstiltskin, The Frog Prince, The Ugly Duckling, The Emperor's New Clothes, The Princess and the Pea, Thumbelina, The Snow Queen, The Little Match Girl, The Steadfast Tin Soldier, The Nightingale, The Wild Swans, The Red Shoes, The Tinderbox, The Swineherd, The Shadow, The Galoshes of Fortune, Puss in Boots, Bluebeard, Donkeyskin, The Twelve Dancing Princesses, The Goose Girl, The Six Swans, The Seven Ravens, The Bremen Town Musicians, The Elves and the Shoemaker, The Fisherman and His Wife, The Valiant Little Tailor, The Brave Little Tailor, Tom Thumb, Hop o My Thumb, The Juniper Tree, Mother Holle, Frau Holle, The Water of Life, The Golden Bird, The White Snake, The Queen Bee, The Crystal Ball, The Devil with the Three Golden Hairs, The Master Thief, The Bremen Town Musicians, Ali Baba, Aladdin, Sinbad, Scheherazade, One Thousand and One Nights, Anansi, Brer Rabbit, Uncle Remus, Paul Bunyan, Johnny Appleseed, Pecos Bill, John Henry, Casey Jones, Rip Van Winkle, The Legend of Sleepy Hollow, Ichabod Crane, Headless Horseman, Momotaro, Urashima Taro, The Tale of the Bamboo Cutter, Kaguya, Issun Boshi, The Grateful Crane, The Tongue Cut Sparrow, Journey to the West, Monkey King, Sun Wukong, The Cowherd and the Weaver Girl, Chang'e, Hou Yi, The Magic Paintbrush, The Butterfly Lovers, Liang Shanbo, Zhu Yingtai, Mulan, The White Snake, Madame White Snake, The Eight Immortals, Nezha, Erlang Shen

# Name a kitchen tool
Knife, Fork, Spoon, Spatula, Whisk, Tongs, Ladle, Peeler, Grater, Colander, Strainer, Sieve, Rolling Pin, Cutting Board, Mixing Bowl, Measuring Cup, Measuring Spoon, Can Opener, Bottle Opener, Corkscrew, Garlic Press, Potato Masher, Pizza Cutter, Cheese Knife, Butter Knife, Steak Knife, Chef Knife, Paring Knife, Bread Knife, Cleaver, Mandoline, Zester, Microplane, Mortar and Pestle, Juicer, Blender, Mixer, Food Processor, Immersion Blender, Stand Mixer, Hand Mixer, Toaster, Toaster Oven, Microwave, Oven, Stove, Grill, Slow Cooker, Instant Pot, Pressure Cooker, Rice Cooker, Air Fryer, Deep Fryer, Waffle Iron, Panini Press, Electric Kettle, Coffee Maker, Espresso Machine, French Press, Pour Over, Moka Pot, Percolator, Tea Kettle, Teapot, Dutch Oven, Skillet, Frying Pan, Saucepan, Stockpot, Wok, Griddle, Roasting Pan, Baking Sheet, Cake Pan, Muffin Tin, Loaf Pan, Pie Dish, Casserole Dish, Ramekin, Cooling Rack, Pastry Brush, Piping Bag, Cookie Cutter, Cake Stand, Timer, Thermometer, Scale, Funnel, Salad Spinner, Ice Cream Scoop, Melon Baller, Apple Corer, Cherry Pitter, Nutcracker, Lobster Cracker, Oyster Knife, Fish Spatula, Offset Spatula, Bench Scraper, Dough Scraper, Proofing Basket, Banneton, Pizza Stone, Pizza Peel, Tagine, Paella Pan, Crepe Pan, Tamagoyaki Pan, Takoyaki Pan, Donabe, Steamer Basket, Bamboo Steamer, Idli Maker, Dosa Tawa, Tandoor

# Name a piece of furniture
Chair, Table, Sofa, Couch, Bed, Desk, Dresser, Bookcase, Shelf, Cabinet, Wardrobe, Armoire, Nightstand, Coffee Table, End Table, Dining Table, Dining Chair, Recliner, Loveseat, Ottoman, Bench, Stool, Bar Stool, Rocking Chair, Bean Bag, Futon, Daybed, Bunk Bed, Crib, Changing Table, High Chair, TV Stand, Entertainment Center, Sideboard, Buffet, Hutch, China Cabinet, Credenza, Console Table, Hall Tree, Coat Rack, Shoe Rack, Vanity, Makeup Table, Filing Cabinet, Office Chair, Drafting Table, Standing Desk, Bookshelf, Ladder Shelf, Cube Storage, Chest, Trunk, Hope Chest, Blanket Chest, Cedar Chest, Toy Box, Toy Chest, Piano, Piano Bench, Grandfather Clock, Room Divider, Screen, Folding Screen, Hammock, Swing, Porch Swing, Adirondack Chair, Patio Chair, Lounge Chair, Chaise, Deck Chair, Picnic Table, Umbrella Stand, Plant Stand, Magazine Rack, Wine Rack, Baker's Rack, Kitchen Island, Kitchen Cart, Bar Cart, Serving Cart, Tea Cart, Trolley, Step Stool, Ladder, Coat Stand, Valet Stand, Jewelry Armoire, Gun Cabinet, Curio Cabinet, Display Case, Vitrine, Etagere, Whatnot, Secretary Desk, Roll Top Desk, Writing Desk, Partners Desk, Executive Desk, Conference Table, Drafting Stool, Kneeling Chair, Saddle Stool, Papasan, Egg Chair, Barcelona Chair, Eames Chair, Wishbone Chair, Windsor Chair, Morris Chair, Club Chair, Wingback, Chesterfield, Camelback, Lawson, Tuxedo Sofa, Sectional, Modular Sofa, Sleeper Sofa, Sofa Bed, Murphy Bed, Trundle, Canopy Bed, Four Poster, Platform Bed, Waterbed, Air Mattress, Cot, Hammock, Crib, Bassinet, Cradle, Moses Basket

# Name a school supply
Pencil, Pen, Eraser, Ruler, Notebook, Paper, Marker, Crayon, Highlighter, Glue, Scissors, Stapler, Tape, Folder, Binder, Backpack, Calculator, Compass, Protractor, Sharpener, Correction Fluid, White Out, Index Card, Flashcard, Sticky Note, Post It, Paperclip, Binder Clip, Rubber Band, Push Pin, Thumbtack, Hole Punch, Three Hole Punch, Clipboard, Chalk, Whiteboard Marker, Dry Erase Marker, Expo Marker, Chalkboard, Whiteboard, Bulletin Board, Corkboard, Globe, Map, Atlas, Dictionary, Thesaurus, Textbook, Workbook, Planner, Agenda, Calendar, Lunchbox, Water Bottle, Pencil Case, Pencil Pouch, Locker, Desk, Chair, Chalk Dust, Overhead Projector, Projector, Smartboard, Laptop, Tablet, Chromebook, Headphones, Earbuds, USB Drive, Flash Drive, Graph Paper, Construction Paper, Tissue Paper, Crepe Paper, Yarn, Pipe Cleaner, Googly Eyes, Popsicle Stick, Cotton Ball, Glitter, Sequins, Felt, Foam, Cardstock, Poster Board, Bristol Board, Tracing Paper, Carbon Paper, Graphite, Charcoal, Pastel, Watercolor, Acrylic, Tempera, Finger Paint, Paintbrush, Palette, Easel, Smock, Apron, Lab Coat, Safety Goggles, Beaker, Test Tube, Bunsen Burner, Microscope, Slide, Petri Dish, Graduated Cylinder, Pipette, Dropper, Scale, Balance, Magnet, Battery, Wire, Bulb, Circuit, Voltmeter, Ammeter, Thermometer, Barometer, Stopwatch, Metronome, Recorder, Tambourine, Triangle, Xylophone

# Name a hand tool
Hammer, Screwdriver, Wrench, Pliers, Saw, Drill, Level, Tape Measure, Utility Knife, Chisel, File, Clamp, Vise, Allen Wrench, Hex Key, Socket, Ratchet, Torque Wrench, Crescent Wrench, Pipe Wrench, Monkey Wrench, Needle Nose Pliers, Locking Pliers, Vice Grips, Wire Cutters, Wire Strippers, Tin Snips, Bolt Cutters, Hacksaw, Coping Saw, Jigsaw, Circular Saw, Miter Saw, Table Saw, Band Saw, Reciprocating Saw, Chainsaw, Handsaw, Rip Saw, Crosscut Saw, Backsaw, Dovetail Saw, Japanese Saw, Pull Saw, Plane, Block Plane, Jack Plane, Jointer Plane, Spokeshave, Drawknife, Adze, Axe, Hatchet, Maul, Splitting Maul, Sledgehammer, Mallet, Rubber Mallet, Dead Blow Hammer, Ball Peen Hammer, Claw Hammer, Framing Hammer, Tack Hammer, Brad Nailer, Nail Gun, Staple Gun, Rivet Gun, Caulk Gun, Glue Gun, Heat Gun, Soldering Iron, Multimeter, Stud Finder, Laser Level, Chalk Line, Plumb Bob, Square, Speed Square, Combination Square, Framing Square, Bevel, Sliding Bevel, Marking Gauge, Caliper, Micrometer, Feeler Gauge, Punch, Center Punch, Pin Punch, Awl, Scratch Awl, Pry Bar, Crowbar, Wonder Bar, Cat's Paw, Nail Puller, Staple Remover, Putty Knife, Scraper, Paint Brush, Roller, Tray, Drop Cloth, Sandpaper, Sanding Block, Orbital Sander, Belt Sander, Angle Grinder, Bench Grinder, Dremel, Rotary Tool, Router, Lathe, Drill Press, Shop Vac, Air Compressor, Impact Driver, Impact Wrench, Reciprocating Saw, Oscillating Tool, Multi Tool, Swiss Army Knife, Leatherman, Pocket Knife, Box Cutter, Carpet Knife, Glass Cutter, Tile Cutter, Pipe Cutter, Tubing Cutter, Flaring Tool, Basin Wrench, Strap Wrench, Oil Filter Wrench, Lug Wrench, Tire Iron, Jack, Jack Stand, Floor Jack, Bottle Jack, Come Along, Winch, Pulley, Block and Tackle

# Name a vehicle
Car, Truck, Bus, Train, Bicycle, Motorcycle, Scooter, Boat, Ship, Airplane, Helicopter, Submarine, Taxi, Ambulance, Fire Truck, Police Car, Van, SUV, Pickup, Jeep, Convertible, Limousine, Minivan, RV, Camper, Trailer, Semi Truck, Eighteen Wheeler, Dump Truck, Cement Mixer, Tow Truck, Garbage Truck, Snowplow, Tractor, Combine, Bulldozer, Excavator, Crane, Forklift, Golf Cart, Go Kart, ATV, Quad, Dirt Bike, Moped, Vespa, Rickshaw, Tuk Tuk, Horse Carriage, Stagecoach, Chariot, Sled, Sleigh, Snowmobile, Jet Ski, Kayak, Canoe, Raft, Yacht, Sailboat, Ferry, Cruise Ship, Cargo Ship, Tanker, Tugboat, Barge, Hovercraft, Hydrofoil, Catamaran, Trimaran, Gondola, Junk, Dhow, Sampan, Dinghy, Rowboat, Paddleboat, Steamboat, Submarine, Aircraft Carrier, Destroyer, Frigate, Battleship, Cruiser, Cutter, Icebreaker, Hot Air Balloon, Blimp, Zeppelin, Glider, Hang Glider, Paraglider, Ultralight, Seaplane, Floatplane, Biplane, Jet, Jumbo Jet, Concorde, Space Shuttle, Rocket, Satellite, Rover, Segway, Hoverboard, Unicycle, Tricycle, Tandem Bike, Recumbent Bike, Penny Farthing, Velocipede, Skateboard, Longboard, Roller Skates, Inline Skates, Ice Skates, Ski, Snowboard, Sled, Toboggan, Luge, Bobsled, Skeleton, Cable Car, Gondola Lift, Chairlift, Funicular, Tram, Streetcar, Trolley, Light Rail, Subway, Metro, Monorail, Maglev, Bullet Train, High Speed Rail, Freight Train, Steam Locomotive, Diesel Locomotive, Caboose, Boxcar, Tanker Car, Flatcar, Hopper, Gondola Car, Autorack, Well Car, Intermodal, Container Ship, Freighter, Panamax, ULCC, VLCC, Bulk Carrier, Ro Ro, LNG Carrier, Reefer, Heavy Lift, Semi Submersible

# Name a toy
Lego, Barbie, Hot Wheels, Action Figure, Teddy Bear, Doll, Yo Yo, Rubik's Cube, Play Doh, Silly Putty, Slinky, Frisbee, Hula Hoop, Jump Rope, Kite, Marble, Jacks, Top, Spinning Top, Beyblade, Pokemon Card, Magic Card, Yu Gi Oh, Board Game, Puzzle, Jigsaw, Building Blocks, Lincoln Logs, Tinkertoy, Erector Set, K'Nex, Magna Tiles, Duplo, Mega Bloks, Playmobil, Transformers, G I Joe, He Man, Teenage Mutant Ninja Turtles, Power Rangers, My Little Pony, Polly Pocket, Cabbage Patch, American Girl, Bratz, Monster High, Rainbow High, LOL Surprise, Hatchimals, Furby, Tamagotchi, Digimon, Beanie Baby, Webkinz, Squishmallow, Fidget Spinner, Pop It, Simple Dimple, Stress Ball, Koosh Ball, Super Ball, Bouncy Ball, Beach Ball, Water Balloon, Super Soaker, Nerf Gun, Nerf Dart, Water Gun, Cap Gun, Slingshot, Bow and Arrow, Dartboard, Ping Pong, Foosball, Air Hockey, Pool Table, Pinball, Arcade, Video Game, Game Boy, Nintendo, PlayStation, Xbox, Switch, Wii, Atari, Sega, Tamagotchi, Digivice, Pokedex, Light Bright, Etch A Sketch, Lite Brite, Speak and Spell, Simon, Bop It, Twister, Operation, Hungry Hungry Hippos, Mouse Trap, Connect Four, Battleship, Guess Who, Trouble, Sorry, Candy Land, Chutes and Ladders, Monopoly, Scrabble, Clue, Risk, Chess, Checkers, Backgammon, Go, Mancala, Jenga, Uno, Cards, Playing Cards, Dominoes, Mahjong, Tangram, Origami, Paper Airplane, Paper Boat, Sock Puppet, Hand Puppet, Marionette, Ventriloquist Dummy, Rocking Horse, Hobby Horse, Stick Horse, Wagon, Radio Flyer, Tricycle, Scooter, Skateboard, Roller Skates, Pogo Stick, Stilts, Unicycle, Balance Bike, Training Wheels, Helmet, Knee Pads, Elbow Pads, Wrist Guards

# Name a tennis player
Serena Williams, Roger Federer, Rafael Nadal, Novak Djokovic, Venus Williams, Andy Murray, Maria Sharapova, Steffi Graf, Martina Navratilova, Pete Sampras, Andre Agassi, Bjorn Borg, John McEnroe, Jimmy Connors, Chris Evert, Billie Jean King, Arthur Ashe, Rod Laver, Ken Rosewall, Roy Emerson, Margaret Court, Evonne Goolagong, Martina Hingis, Lindsay Davenport, Jennifer Capriati, Monica Seles, Justine Henin, Kim Clijsters, Amelie Mauresmo, Mary Pierce, Arantxa Sanchez Vicario, Conchita Martinez, Gabriela Sabatini, Tracy Austin, Hana Mandlikova, Pam Shriver, Virginia Wade, Ann Jones, Margaret Osborne duPont, Louise Brough, Maureen Connolly, Althea Gibson, Darlene Hard, Maria Bueno, Margaret Smith Court, Billie Jean Moffitt, Evonne Goolagong Cawley, Chris Evert Lloyd, Tracy Austin, Andrea Jaeger, Hana Mandlikova, Martina Navratilova, Steffi Graf, Gabriela Sabatini, Monica Seles, Arantxa Sanchez, Conchita Martinez, Mary Pierce, Lindsay Davenport, Martina Hingis, Jennifer Capriati, Venus Williams, Serena Williams, Justine Henin, Kim Clijsters, Amelie Mauresmo, Maria Sharapova, Ana Ivanovic, Jelena Jankovic, Dinara Safina, Caroline Wozniacki, Victoria Azarenka, Petra Kvitova, Li Na, Angelique Kerber, Garbine Muguruza, Simona Halep, Naomi Osaka, Ashleigh Barty, Iga Swiatek, Aryna Sabalenka, Coco Gauff, Elena Rybakina, Ons Jabeur, Jessica Pegula, Madison Keys, Sloane Stephens, Sofia Kenin, Bianca Andreescu, Emma Raducanu, Leylah Fernandez, Paula Badosa, Barbora Krejcikova, Marketa Vondrousova, Karolina Muchova, Jasmine Paolini, Qinwen Zheng, Danielle Collins, Amanda Anisimova, Coco Vandeweghe, Madison Brengle, Alison Riske, Shelby Rogers, Danielle Collins, Sofia Kenin, Naomi Osaka, Andy Roddick, Jim Courier, Michael Chang, Pete Sampras, Andre Agassi, Todd Martin, Marcelo Rios, Gustavo Kuerten, Marat Safin, Lleyton Hewitt, Juan Carlos Ferrero, Andy Roddick, Roger Federer, Rafael Nadal, Novak Djokovic, Andy Murray, Stan Wawrinka, Marin Cilic, Juan Martin del Potro, Kei Nishikori, Milos Raonic, Tomas Berdych, David Ferrer, Jo Wilfried Tsonga, Gael Monfils, Richard Gasquet, Gilles Simon, Fernando Verdasco, Nicolas Almagro, David Nalbandian, Nikolay Davydenko, Ivan Ljubicic, Mario Ancic, Marcos Baghdatis, James Blake, Tommy Haas, Nicolas Kiefer, Rainer Schuettler, Sebastien Grosjean, Arnaud Clement, Fabrice Santoro, Yevgeny Kafelnikov, Yevgeny Kafelnikov, Carlos Moya, Alex Corretja, Albert Costa, Sergi Bruguera, Thomas Muster, Michael Stich, Boris Becker, Stefan Edberg, Mats Wilander, Ivan Lendl, Pat Cash, Pat Rafter, Goran Ivanisevic, Richard Krajicek, Michael Chang, Jim Courier, Pete Sampras, Andre Agassi, Carlos Alcaraz, Jannik Sinner, Daniil Medvedev, Alexander Zverev, Stefanos Tsitsipas, Dominic Thiem, Holger Rune, Casper Ruud, Andrey Rublev, Taylor Fritz, Tommy Paul, Frances Tiafoe, Ben Shelton, Sebastian Korda, Brandon Nakashima, Jenson Brooksby, Jack Draper, Cameron Norrie, Andy Murray, Dan Evans, Kyle Edmund, Liam Broady, Cameron Norrie

# Name a soccer player
Lionel Messi, Cristiano Ronaldo, Pele, Diego Maradona, Johan Cruyff, Franz Beckenbauer, Zinedine Zidane, Ronaldinho, Ronaldo, Ronaldinho Gaucho, Neymar, Kylian Mbappe, Erling Haaland, Mohamed Salah, Kevin De Bruyne, Luka Modric, Toni Kroos, Andres Iniesta, Xavi, Sergio Ramos, Gerard Pique, Carles Puyol, Iker Casillas, Gianluigi Buffon, Manuel Neuer, Lev Yashin, Gordon Banks, Dino Zoff, Peter Schmeichel, Oliver Kahn, Iker Casillas, Gianluigi Buffon, Paolo Maldini, Franco Baresi, Fabio Cannavaro, Alessandro Nesta, Cafu, Roberto Carlos, Dani Alves, Marcelo, Philipp Lahm, Ashley Cole, Sergio Ramos, Virgil van Dijk, Sergio Busquets, Xabi Alonso, Andrea Pirlo, Paul Scholes, Steven Gerrard, Frank Lampard, Patrick Vieira, Roy Keane, David Beckham, Ryan Giggs, Paul Pogba, N'Golo Kante, Casemiro, Rodri, Declan Rice, Jude Bellingham, Pedri, Gavi, Jamal Musiala, Florian Wirtz, Phil Foden, Bukayo Saka, Vinicius Junior, Rodrygo, Endrick, Lamine Yamal, Pedri, Gavi, Ansu Fati, Ferran Torres, Alvaro Morata, Fernando Torres, David Villa, Raul, Emilio Butragueno, Hugo Sanchez, Alfredo Di Stefano, Ferenc Puskas, Eusebio, George Best, Bobby Charlton, Bobby Moore, Geoff Hurst, Gordon Banks, Lev Yashin, Garrincha, Jairzinho, Tostao, Rivelino, Carlos Alberto, Didi, Vava, Zagallo, Nilton Santos, Djalma Santos, Bellini, Mauro, Zito, Pele, Garrincha, Romario, Bebeto, Rivaldo, Ronaldinho, Kaka, Cafu, Roberto Carlos, Lucio, Juan, Gilberto Silva, Emerson, Ze Roberto, Ronaldinho, Ronaldo, Adriano, Robinho, Kaka, Neymar, Coutinho, Firmino, Casemiro, Alisson, Ederson, Thiago Silva, Marquinhos, Dani Alves, Marcelo, David Luiz, Thiago Silva, Lucio, Juan, Cafu, Roberto Carlos, Ronaldinho, Kaka, Ronaldo, Adriano, Robinho, Neymar, Vinicius, Rodrygo, Endrick, Richarlison, Antony, Raphinha, Casemiro, Fabinho, Fred, Fernandinho, Paulinho, Oscar, Willian, Hulk, Diego Costa, Diego, Kaka, Ronaldinho, Ronaldo, Rivaldo, Romario, Bebeto, Careca, Socrates, Zico, Falcao, Junior, Leandro, Oscar, Cerezo, Toninho Cerezo, Socrates, Zico, Falcao, Junior, Leandro, Eder, Serginho, Careca, Muller, Bebeto, Romario, Ronaldo, Rivaldo, Ronaldinho, Kaka, Neymar

# Name an NBA player
Michael Jordan, LeBron James, Kobe Bryant, Magic Johnson, Larry Bird, Shaquille O'Neal, Tim Duncan, Kareem Abdul Jabbar, Wilt Chamberlain, Bill Russell, Stephen Curry, Kevin Durant, Giannis Antetokounmpo, Nikola Jokic, Luka Doncic, Kawhi Leonard, James Harden, Russell Westbrook, Chris Paul, Dwyane Wade, Dirk Nowitzki, Kevin Garnett, Allen Iverson, Tracy McGrady, Vince Carter, Carmelo Anthony, Paul Pierce, Ray Allen, Jason Kidd, Steve Nash, Jason Williams, Penny Hardaway, Grant Hill, Alonzo Mourning, Patrick Ewing, Hakeem Olajuwon, David Robinson, Charles Barkley, Karl Malone, John Stockton, Scottie Pippen, Dennis Rodman, Toni Kukoc, Horace Grant, B J Armstrong, Steve Kerr, Ron Harper, Luc Longley, Bill Cartwright, John Paxson, Michael Jordan, Scottie Pippen, Dennis Rodman, Toni Kukoc, Luc Longley, Steve Kerr, Ron Harper, Randy Brown, Jud Buechler, Bill Wennington, Dickey Simpkins, Jason Caffey, Robert Parish, Brian Williams, James Edwards, Jack Haley, Pete Myers, Jo Jo English, Corie Blount, Larry Krystkowiak, Dickey Simpkins, Jason Caffey, Randy Brown, Judson Buechler, Bill Wennington, Steve Kerr, Ron Harper, Luc Longley, Toni Kukoc, Dennis Rodman, Scottie Pippen, Michael Jordan, Kareem Abdul Jabbar, Magic Johnson, James Worthy, Byron Scott, Michael Cooper, A C Green, Kurt Rambis, Bob McAdoo, Mychal Thompson, Jamaal Wilkes, Norm Nixon, Kareem, Magic, Worthy, Scott, Cooper, Green, Rambis, McAdoo, Thompson, Wilkes, Nixon, Larry Bird, Kevin McHale, Robert Parish, Danny Ainge, Dennis Johnson, Bill Walton, Cedric Maxwell, Gerald Henderson, M L Carr, Rick Robey, Larry Bird, McHale, Parish, Ainge, Johnson, Walton, Maxwell, Henderson, Carr, Robey, Bill Russell, Bob Cousy, Bill Sharman, Tom Heinsohn, Sam Jones, K C Jones, John Havlicek, Dave Cowens, Jo Jo White, Paul Silas, Don Nelson, Satch Sanders, Frank Ramsey, Tom Sanders, Jim Loscutoff, Gene Conley, Arnie Risen, Easy Ed Macauley, Bob Cousy, Bill Sharman, Tom Heinsohn, Sam Jones, K C Jones, John Havlicek, Dave Cowens, Jo Jo White, Paul Silas, Don Nelson, Wilt Chamberlain, Jerry West, Elgin Baylor, Kareem Abdul Jabbar, Magic Johnson, James Worthy, Kobe Bryant, Shaquille O Neal, Pau Gasol, Lamar Odom, Derek Fisher, Ron Artest, Andrew Bynum, Metta World Peace, Pau Gasol, Lamar Odom, Derek Fisher, Trevor Ariza, Jordan Farmar, Sasha Vujacic, Luke Walton, Adam Morrison, DJ Mbenga, Josh Powell, Shannon Brown, Didier Ilunga Mbenga

# Name a Formula 1 driver
Lewis Hamilton, Michael Schumacher, Ayrton Senna, Alain Prost, Sebastian Vettel, Max Verstappen, Fernando Alonso, Niki Lauda, Jackie Stewart, Jim Clark, Juan Manuel Fangio, Stirling Moss, Graham Hill, Emerson Fittipaldi, Nelson Piquet, Nigel Mansell, Damon Hill, Mika Hakkinen, Kimi Raikkonen, Jenson Button, Nico Rosberg, Daniel Ricciardo, Charles Leclerc, Lando Norris, George Russell, Oscar Piastri, Carlos Sainz, Sergio Perez, Valtteri Bottas, Pierre Gasly, Esteban Ocon, Lance Stroll, Yuki Tsunoda, Zhou Guanyu, Kevin Magnussen, Nico Hulkenberg, Alexander Albon, Logan Sargeant, Nyck de Vries, Liam Lawson, Oliver Bearman, Franco Colapinto, Jack Doohan, Andrea Kimi Antonelli, Gabriel Bortoleto, Isack Hadjar, Arvid Lindblad, Kimi Antonelli, Franco Colapinto, Jack Doohan, Oliver Bearman, Liam Lawson, Isack Hadjar, Gabriel Bortoleto, Arvid Lindblad, Kimi Antonelli, Franco Colapinto, Jack Doohan, Oliver Bearman, Liam Lawson, Isack Hadjar, Gabriel Bortoleto, Arvid Lindblad, Kimi Antonelli, Franco Colapinto, Jack Doohan, Oliver Bearman, Liam Lawson, Isack Hadjar, Gabriel Bortoleto, Arvid Lindblad, Mario Andretti, Emerson Fittipaldi, James Hunt, Jody Scheckter, Alan Jones, Keke Rosberg, Nelson Piquet, Alain Prost, Ayrton Senna, Nigel Mansell, Damon Hill, Jacques Villeneuve, Mika Hakkinen, Michael Schumacher, Fernando Alonso, Kimi Raikkonen, Lewis Hamilton, Jenson Button, Sebastian Vettel, Nico Rosberg, Lewis Hamilton, Max Verstappen, Lando Norris, Oscar Piastri, Charles Leclerc, George Russell, Carlos Sainz, Sergio Perez, Fernando Alonso, Lewis Hamilton, Max Verstappen, Lando Norris, Oscar Piastri, Charles Leclerc, George Russell, Carlos Sainz, Sergio Perez, Fernando Alonso, Lance Stroll, Pierre Gasly, Esteban Ocon, Alexander Albon, Yuki Tsunoda, Liam Lawson, Isack Hadjar, Gabriel Bortoleto, Nico Hulkenberg, Oliver Bearman, Franco Colapinto, Jack Doohan, Andrea Kimi Antonelli, Arvid Lindblad

# Name a Beatles song
Hey Jude, Let It Be, Yesterday, Come Together, Help, A Hard Day's Night, Twist and Shout, I Want to Hold Your Hand, She Loves You, Love Me Do, Please Please Me, From Me to You, All My Loving, Can't Buy Me Love, Eight Days a Week, Ticket to Ride, Day Tripper, We Can Work It Out, Paperback Writer, Eleanor Rigby, Yellow Submarine, Penny Lane, Strawberry Fields Forever, All You Need Is Love, Hello Goodbye, Lady Madonna, Hey Jude, Revolution, Get Back, The Ballad of John and Yoko, Something, Come Together, Let It Be, The Long and Winding Road, Across the Universe, Free as a Bird, Real Love, Now and Then, In My Life, Norwegian Wood, Michelle, Girl, Drive My Car, Nowhere Man, Taxman, Eleanor Rigby, I'm Only Sleeping, Love You To, Here There and Everywhere, Yellow Submarine, She Said She Said, Good Day Sunshine, And Your Bird Can Sing, For No One, Doctor Robert, I Want to Tell You, Got to Get You into My Life, Tomorrow Never Knows, Sgt Pepper, With a Little Help from My Friends, Lucy in the Sky with Diamonds, Getting Better, Fixing a Hole, She's Leaving Home, Being for the Benefit of Mr Kite, Within You Without You, When I'm Sixty Four, Lovely Rita, Good Morning Good Morning, A Day in the Life, Magical Mystery Tour, The Fool on the Hill, Flying, Blue Jay Way, Your Mother Should Know, I Am the Walrus, Hello Goodbye, Strawberry Fields Forever, Penny Lane, Baby You're a Rich Man, All You Need Is Love, Back in the USSR, Dear Prudence, Glass Onion, Ob La Di Ob La Da, Wild Honey Pie, The Continuing Story of Bungalow Bill, While My Guitar Gently Weeps, Happiness Is a Warm Gun, Martha My Dear, I'm So Tired, Blackbird, Piggies, Rocky Raccoon, Don't Pass Me By, Why Don't We Do It in the Road, I Will, Julia, Birthday, Yer Blues, Mother Nature's Son, Everybody's Got Something to Hide Except Me and My Monkey, Sexy Sadie, Helter Skelter, Long Long Long, Revolution 1, Honey Pie, Savoy Truffle, Cry Baby Cry, Revolution 9, Good Night, Come Together, Something, Maxwell's Silver Hammer, Oh Darling, Octopus's Garden, I Want You She's So Heavy, Here Comes the Sun, Because, You Never Give Me Your Money, Sun King, Mean Mr Mustard, Polythene Pam, She Came in Through the Bathroom Window, Golden Slumbers, Carry That Weight, The End, Her Majesty, Two of Us, Dig a Pony, Across the Universe, I Me Mine, Dig It, Let It Be, Maggie Mae, I've Got a Feeling, One After 909, The Long and Winding Road, For You Blue, Get Back

# Name a Disney song
Let It Go, A Whole New World, Under the Sea, Beauty and the Beast, Hakuna Matata, Circle of Life, Can You Feel the Love Tonight, Colors of the Wind, I'll Make a Man Out of You, Reflection, Go the Distance, Zero to Hero, You'll Be in My Heart, Strangers Like Me, Two Worlds, You'll Be in My Heart, When She Loved Me, You've Got a Friend in Me, I See the Light, How Far I'll Go, We Know the Way, You're Welcome, Into the Unknown, Show Yourself, Lost in the Woods, Speechless, All Is Found, The Next Right Thing, Surface Pressure, We Don't Talk About Bruno, Waiting on a Miracle, What Else Can I Do, Dos Oruguitas, All of You, This Wish, I'm a Star, At All Costs, Knowing What I Know Now, This Is The Thanks I Get, Welcome to Rosas, This Wish, I'm a Star, At All Costs, Knowing What I Know Now, Part of Your World, Poor Unfortunate Souls, Kiss the Girl, Under the Sea, Les Poissons, Daughters of Triton, Fathoms Below, Human Stuff, One Jump Ahead, Friend Like Me, Prince Ali, A Whole New World, Arabian Nights, One Jump, Friend Like Me, Be Our Guest, Belle, Gaston, Something There, Human Again, Beauty and the Beast, The Mob Song, Home, How Does a Moment Last Forever, Days in the Sun, Evermore, Aria, Be Our Guest, Belle, Just Around the Riverbend, Colors of the Wind, Savages, If I Never Knew You, Mine Mine Mine, Steady as the Beating Drum, Just Around the Riverbend, I'll Make a Man Out of You, Honor to Us All, Reflection, A Girl Worth Fighting For, True to Your Heart, Written in Stone, Keep It Real, Reflection, Go the Distance, The Gospel Truth, Zero to Hero, I Won't Say I'm in Love, A Star Is Born, Shooting Star, Go the Distance, You'll Be in My Heart, Two Worlds, Strangers Like Me, Son of Man, Trashin the Camp, You'll Be in My Heart, Two Worlds, When She Loved Me, You've Got a Friend in Me, Strange Things, I Will Go Sailing No More, Woody's Roundup, When She Loved Me, I See the Light, When Will My Life Begin, Mother Knows Best, I've Got a Dream, I See the Light, Healing Incantation, Something That I Want, How Far I'll Go, Where You Are, We Know the Way, How Far I'll Go, You're Welcome, Shiny, Know Who You Are, Warrior Face, We Know the Way, Let It Go, Do You Want to Build a Snowman, For the First Time in Forever, Love Is an Open Door, Reindeer Are Better Than People, In Summer, Fixer Upper, Let It Go, Vuelie, Frozen Heart, For the First Time in Forever Reprise, Fixer Upper, Let It Go

# Name an Oscar Best Picture winner
Wings, The Broadway Melody, All Quiet on the Western Front, Cimarron, Grand Hotel, Cavalcade, It Happened One Night, Mutiny on the Bounty, The Great Ziegfeld, The Life of Emile Zola, You Can't Take It with You, Gone with the Wind, Rebecca, How Green Was My Valley, Mrs Miniver, Casablanca, Going My Way, The Lost Weekend, The Best Years of Our Lives, Gentleman's Agreement, Hamlet, All the King's Men, All About Eve, An American in Paris, The Greatest Show on Earth, From Here to Eternity, On the Waterfront, Marty, Around the World in 80 Days, The Bridge on the River Kwai, Gigi, Ben Hur, The Apartment, West Side Story, Lawrence of Arabia, Tom Jones, My Fair Lady, The Sound of Music, A Man for All Seasons, In the Heat of the Night, Oliver, Midnight Cowboy, Patton, The French Connection, The Godfather, The Sting, The Godfather Part II, One Flew Over the Cuckoo's Nest, Rocky, Annie Hall, The Deer Hunter, Kramer vs Kramer, Ordinary People, Chariots of Fire, Gandhi, Terms of Endearment, Amadeus, Out of Africa, Platoon, The Last Emperor, Rain Man, Driving Miss Daisy, Dances with Wolves, The Silence of the Lambs, Unforgiven, Schindler's List, Forrest Gump, Braveheart, The English Patient, Titanic, Shakespeare in Love, American Beauty, Gladiator, A Beautiful Mind, Chicago, The Lord of the Rings The Return of the King, Million Dollar Baby, Crash, The Departed, No Country for Old Men, Slumdog Millionaire, The Hurt Locker, The King's Speech, The Artist, Argo, 12 Years a Slave, Birdman, Spotlight, Moonlight, The Shape of Water, Green Book, Parasite, Nomadland, CODA, Everything Everywhere All at Once, Oppenheimer, Anora

# Name a Pixar character
Woody, Buzz Lightyear, Jessie, Bo Peep, Mr Potato Head, Rex, Hamm, Slinky Dog, Bullseye, Forky, Ducky, Bunny, Gabby Gabby, Duke Caboom, Nemo, Marlin, Dory, Crush, Squirt, Gill, Bloat, Peach, Gurgle, Deb, Bubbles, Jacques, Nigel, Bruce, Anchor, Chum, Destiny, Bailey, Hank, Fluke, Rudder, Mr Ray, Lightning McQueen, Mater, Sally, Doc Hudson, Luigi, Guido, Ramone, Flo, Sheriff, Fillmore, Sarge, Lizzie, Red, Mack, Francesco Bernoulli, Holley Shiftwell, Finn McMissile, Jackson Storm, Cruz Ramirez, Smokey, Miss Fritter, Remy, Linguini, Colette, Skinner, Ego, Django, Emile, Gusteau, Horst, Lalo, Mustafa, WALL E, EVE, AUTO, M O, John, Mary, Captain McCrea, Hal, Mr Incredible, Elastigirl, Violet, Dash, Jack Jack, Frozone, Syndrome, Edna Mode, Mirage, Gilbert Huph, Screenslaver, Evelyn Deavor, Winston Deavor, Voyd, Brick, Reflux, He Lectrix, Screech, Carl Fredricksen, Russell, Dug, Kevin, Charles Muntz, Alpha, Beta, Gamma, Ellie, Construction Foreman, Mike Wazowski, Sulley, Boo, Randall, Roz, Celia, Waternoose, Fungus, Dean Hardscrabble, Art, Terri and Terry, Squishy, Don Carlton, Joy, Sadness, Anger, Fear, Disgust, Bing Bong, Riley, Jill, Bill, Anxiety, Envy, Ennui, Embarrassment, Nostalgia, Miguel, Hector, Ernesto de la Cruz, Mama Coco, Abuelita, Dante, Pepita, Imelda, Julio, Victoria, Rosita, Felipe, Oscar, Merida, Elinor, Fergus, Mor'du, the Witch, Harris, Hubert, Hamish, Flik, Atta, Hopper, Dot, Heimlich, Francis, Slim, Rosie, Tuck and Roll, Dim, Manny, Gypsy, P T Flea, Arlo, Spot, Poppa Henry, Momma Ida, Buck, Butch, Nash, Ramsey, Thunderclap, Luca, Alberto, Giulia, Massimo, Ercole, Machiavelli, Daniela, Lorenzo, Joe Gardner, 22, Moonwind, Terry, Dorothea Williams, Libba Gardner, Dez, Miho, Melba, Meilin Lee, Ming Lee, Jin Lee, Miriam, Priya, Abby, Tyler, 4 Town, Mei Mei, Grandma Wu, Aunties, Ember, Wade, Gale, Bernie, Cinder, Clod, Brook, Alan, Fern, Dewey, Flarry, Lake, Ghibli, Sandy, Spark, Ember Lumen, Wade Ripple

# Name a video game character
Mario, Link, Pikachu, Sonic, Kirby, Samus, Master Chief, Lara Croft, Kratos, Nathan Drake, Joel, Ellie, Aloy, Geralt, Cloud, Sephiroth, Solid Snake, Crash Bandicoot, Spyro, Pac Man, Mega Man, Donkey Kong, Yoshi, Bowser, Zelda, Ganondorf, Fox McCloud, Captain Falcon, Ness, Jigglypuff, Charizard, Mewtwo, Lucario, Greninja, Steve, Alex, Creeper, Enderman, Villager, Isabelle, Tom Nook, Doomguy, Gordon Freeman, Chell, GLaDOS, Wheatley, Commander Shepard, Garrus, Tali, Liara, Wrex, Marcus Fenix, Dom, Cole Train, Ezio, Altair, Kassandra, Bayek, Eivor, Jin Sakai, Atsu, Arthur Morgan, John Marston, Dutch van der Linde, Sadie Adler, Trevor, Michael, Franklin, Niko Bellic, CJ, Tommy Vercetti, Claude, Lucia, Jason, Max Payne, Alan Wake, Jesse Faden, Control, Aloy, Horizon, Jin, Ghost, 2B, 9S, A2, Dante, Vergil, Nero, Bayonetta, Jeanne, Ryu, Ken, Chun Li, Guile, Scorpion, Sub Zero, Raiden, Liu Kang, Kitana, Mileena, Johnny Cage, Sonya, Cassie Cage, Jacqui Briggs, Takeda, Kung Jin, Erron Black, D'Vorah, Kotal Kahn, Cassie, Jacqui, Takeda, Kung Jin, Erron Black, D Vorah, Kotal Kahn, Tracer, Widowmaker, Reaper, Mercy, Genji, Hanzo, D Va, Reinhardt, Winston, Mei, Lucio, Zenyatta, Soldier 76, Pharah, Junkrat, Roadhog, Symmetra, Torbjorn, Bastion, Ana, Sombra, Orisa, Doomfist, Moira, Brigitte, Wrecking Ball, Ashe, Baptiste, Sigma, Echo, Sojourn, Junker Queen, Kiriko, Ramattra, Lifeweaver, Illari, Mauga, Venture, Juno, Hazard, Freja, Wuyang

# Name an anime or manga
Naruto, One Piece, Dragon Ball, Attack on Titan, Death Note, Fullmetal Alchemist, Demon Slayer, My Hero Academia, Sailor Moon, Pokemon, Digimon, Yu Gi Oh, Cowboy Bebop, Neon Genesis Evangelion, Ghost in the Shell, Akira, Spirited Away, Princess Mononoke, Howl's Moving Castle, My Neighbor Totoro, Studio Ghibli, Bleach, Hunter x Hunter, JoJo's Bizarre Adventure, One Punch Man, Mob Psycho 100, Tokyo Ghoul, Sword Art Online, Fairy Tail, Black Clover, Jujutsu Kaisen, Chainsaw Man, Spy x Family, Vinland Saga, Berserk, Vagabond, Monster, Pluto, 20th Century Boys, Nana, Fruits Basket, Ouran High School Host Club, Clannad, Your Lie in April, A Silent Voice, Your Name, Weathering With You, Suzume, Perfect Blue, Paprika, Millennium Actress, Tokyo Godfathers, Ghost in the Shell, Akira, Perfect Blue, Serial Experiments Lain, Texhnolyze, Ergo Proxy, Psycho Pass, Steins Gate, Code Geass, Death Note, Monster, Mushishi, Mushishi, Samurai Champloo, Space Dandy, Trigun, Outlaw Star, Gurren Lagann, Kill la Kill, Promare, Little Witch Academia, FLCL, Fooly Cooly, The Tatami Galaxy, Ping Pong the Animation, Devilman Crybaby, Devilman, Mazinger Z, Gundam, Mobile Suit Gundam, Macross, Robotech, Voltron, Transformers, Astro Boy, Tetsuwan Atom, Kimba the White Lion, Speed Racer, Mach GoGoGo, Lupin III, Golgo 13, City Hunter, Cat's Eye, Maison Ikkoku, Ranma 1/2, Inuyasha, Rumiko Takahashi, Detective Conan, Case Closed, Doraemon, Crayon Shin Chan, Chibi Maruko Chan, Sazae San, Anpanman, Hamtaro, Digimon Adventure, Cardcaptor Sakura, Revolutionary Girl Utena, Princess Tutu, Madoka Magica, Puella Magi Madoka Magica, Fate Stay Night, Fate Zero, Fate Apocrypha, Fate Grand Order, Kara no Kyoukai, Garden of Sinners, The Garden of Sinners, Violet Evergarden, March Comes in Like a Lion, Sangatsu no Lion, Haikyuu, Kuroko no Basket, Slam Dunk, Captain Tsubasa, Eyeshield 21, Prince of Tennis, Yuri on Ice, Free, Free Iwatobi Swim Club, Hajime no Ippo, Ashita no Joe, Megalo Box, Baki, Kengan Ashura, Record of Ragnarok, Blue Lock, Ao Ashi, Days, Giant Killing, Ace of Diamond, Major, Cross Game, Touch, Mitsuru Adachi, H2, Slow Step, Short Program, Mix, Cross Game

# Name a war or conflict
World War I, World War II, American Civil War, Revolutionary War, Vietnam War, Korean War, Cold War, Gulf War, Iraq War, Afghanistan War, Crimean War, Napoleonic Wars, Hundred Years War, Thirty Years War, Seven Years War, War of 1812, Mexican American War, Spanish American War, Franco Prussian War, Russo Japanese War, Boer War, Opium Wars, Taiping Rebellion, Boxer Rebellion, Russian Civil War, Spanish Civil War, Winter War, Continuation War, Pacific War, Battle of Britain, D Day, Battle of the Bulge, Battle of Midway, Battle of Stalingrad, Battle of Gettysburg, Battle of Waterloo, Battle of Hastings, Battle of Agincourt, Battle of Trafalgar, Battle of Thermopylae, Battle of Marathon, Peloponnesian War, Punic Wars, Gallic Wars, Crusades, Reconquista, Mongol Invasions, Ottoman Wars, Wars of the Roses, English Civil War, Glorious Revolution, Jacobite Rising, French Revolution, Haitian Revolution, Latin American Wars of Independence, Greek War of Independence, Italian Wars of Unification, American Indian Wars, Trail of Tears, Wounded Knee, Little Bighorn, Alamo, San Jacinto, Yorktown, Saratoga, Bunker Hill, Lexington and Concord, Trenton, Princeton, Valley Forge, Antietam, Fredericksburg, Chancellorsville, Vicksburg, Sherman's March, Appomattox, Pearl Harbor, Hiroshima, Nagasaki, Doolittle Raid, Guadalcanal, Iwo Jima, Okinawa, Normandy, Market Garden, Kursk, El Alamein, Tobruk, Dunkirk, Fall of France, Invasion of Poland, Anschluss, Munich Agreement, Yalta, Potsdam, Korean Armistice, Tet Offensive, Fall of Saigon, Desert Storm, Shock and Awe, Fall of Baghdad, Arab Spring, Syrian Civil War, Russo Ukrainian War, Crimea Annexation, Gaza War, Yom Kippur War, Six Day War, Suez Crisis, Iran Iraq War, Soviet Afghan War, Falklands War, Bosnian War, Kosovo War, Rwandan Genocide, Congo Wars, Darfur, Syrian War, Yemeni Civil War, Libyan Civil War, First Indochina War, Algerian War, Mau Mau Uprising, Angolan Civil War, Mozambican Civil War, Nigerian Civil War, Biafran War, Ethiopian Civil War, Eritrean War, Somali Civil War, Liberian Civil War, Sierra Leone Civil War, Sudanese Civil War, South Sudanese Civil War

# Name an empire or civilization
Roman Empire, Ottoman Empire, British Empire, Mongol Empire, Persian Empire, Byzantine Empire, Holy Roman Empire, Spanish Empire, Portuguese Empire, French Empire, Russian Empire, Austro Hungarian Empire, Qing Dynasty, Han Dynasty, Tang Dynasty, Ming Dynasty, Yuan Dynasty, Song Dynasty, Shang Dynasty, Zhou Dynasty, Qin Dynasty, Sui Dynasty, Xia Dynasty, Egyptian Empire, New Kingdom, Old Kingdom, Middle Kingdom, Ptolemaic Egypt, Assyrian Empire, Babylonian Empire, Akkadian Empire, Sumer, Hittite Empire, Median Empire, Achaemenid Empire, Parthian Empire, Sassanian Empire, Seleucid Empire, Macedonian Empire, Athenian Empire, Sparta, Carthage, Phoenicia, Minoan Civilization, Mycenaean Greece, Indus Valley, Harappa, Mohenjo Daro, Maurya Empire, Gupta Empire, Mughal Empire, Maratha Empire, Chola Empire, Vijayanagara, Delhi Sultanate, Khmer Empire, Srivijaya, Majapahit, Ayutthaya, Sukhothai, Dai Viet, Joseon, Goryeo, Silla, Goguryeo, Baekje, Yamato, Heian, Kamakura, Muromachi, Tokugawa, Meiji, Aztec Empire, Inca Empire, Maya Civilization, Olmec, Toltec, Teotihuacan, Zapotec, Mixtec, Mississippian, Cahokia, Ancestral Puebloans, Hohokam, Mogollon, Inuit, Norse, Viking, Kievan Rus, Golden Horde, Timurid Empire, Safavid Empire, Afsharid, Qajar, Pahlavi, Mali Empire, Songhai Empire, Ghana Empire, Kanem Bornu, Aksum, Great Zimbabwe, Kingdom of Kongo, Benin Empire, Oyo Empire, Ashanti Empire, Dahomey, Zulu Kingdom, Ethiopian Empire, Solomonic Dynasty, Kingdom of Kush, Nubia, Carthaginian Empire, Vandal Kingdom, Visigothic Kingdom, Ostrogothic Kingdom, Frankish Empire, Carolingian Empire, Merovingian, Capetian, Valois, Bourbon, Habsburg, Hohenzollern, Romanov, Tudor, Stuart, Hanover, Windsor, Plantagenet, Lancaster, York, Angevin, Norman, Anglo Saxon, Wessex, Mercia, Northumbria, East Anglia, Kent, Sussex, Essex

# Name an ancient civilization
Egypt, Mesopotamia, Sumer, Akkad, Babylon, Assyria, Persia, Greece, Rome, China, India, Indus Valley, Maya, Aztec, Inca, Olmec, Phoenicia, Carthage, Hittites, Minoans, Mycenaeans, Etruscans, Celts, Gauls, Britons, Picts, Scots, Vikings, Norse, Slavs, Scythians, Sarmatians, Huns, Mongols, Turks, Arabs, Hebrews, Israelites, Canaanites, Philistines, Moabites, Edomites, Ammonites, Arameans, Elamites, Medes, Lydians, Phrygians, Thracians, Illyrians, Dacians, Getians, Iberians, Lusitanians, Celtiberians, Tartessos, Nuragic, Villanovan, Hallstatt, La Tene, Urnfield, Bell Beaker, Corded Ware, Linear Pottery, Vinca, Cucuteni Trypillia, Yangshao, Longshan, Liangzhu, Sanxingdui, Jomon, Yayoi, Kofun, Mumun, Gojoseon, Dongyi, Buyeo, Okjeo, Dongye, Samhan, Mahan, Jinhan, Byeonhan, Funan, Chenla, Champa, Dvaravati, Pyu, Thaton, Pagan, Bagan, Angkor, Srivijaya, Sailendra, Mataram, Kediri, Singhasari, Majapahit, Sunda, Bali, Tondo, Butuan, Ma i, Madja as, Sulu, Maguindanao, Lanna, Lan Xang, Sukhothai, Ayutthaya, Dai Viet, Champa, Funan, Chenla, Zhenla, Angkor, Khmer, Hariphunchai, Thaton, Pagan, Toungoo, Konbaung, Ava, Prome, Arakan, Pegu, Hanthawaddy, Lan Na, Lan Xang, Sukhothai, Ayutthaya, Rattanakosin, Chakri

# Name a US document or symbol
Declaration of Independence, Constitution, Bill of Rights, Federalist Papers, Gettysburg Address, Emancipation Proclamation, Articles of Confederation, Mayflower Compact, Magna Carta is British, Common Sense, Federalist 10, Federalist 51, Monroe Doctrine, Truman Doctrine, Marshall Plan, New Deal, Great Society, Civil Rights Act, Voting Rights Act, Americans with Disabilities Act, Social Security Act, Sherman Antitrust Act, Homestead Act, Morrill Act, Dawes Act, Indian Removal Act, Fugitive Slave Act, Kansas Nebraska Act, Missouri Compromise, Compromise of 1850, Northwest Ordinance, Land Ordinance, Judiciary Act, Alien and Sedition Acts, Embargo Act, Non Intercourse Act, Force Bill, Tariff of Abominations, Compromise Tariff, Wilmot Proviso, Ostend Manifesto, Crittenden Compromise, Confiscation Acts, Homestead Act, Pacific Railway Act, Morrill Land Grant Act, National Banking Act, Legal Tender Act, Revenue Act, Internal Revenue Act, Enrollment Act, Wade Davis Bill, Thirteenth Amendment, Fourteenth Amendment, Fifteenth Amendment, Sixteenth Amendment, Seventeenth Amendment, Eighteenth Amendment, Nineteenth Amendment, Twentieth Amendment, Twenty First Amendment, Twenty Second Amendment, Twenty Third Amendment, Twenty Fourth Amendment, Twenty Fifth Amendment, Twenty Sixth Amendment, Twenty Seventh Amendment, Liberty Bell, Statue of Liberty, Bald Eagle, Uncle Sam, Stars and Stripes, Star Spangled Banner, Pledge of Allegiance, Great Seal, White House, Capitol, Washington Monument, Lincoln Memorial, Jefferson Memorial, Mount Rushmore, Independence Hall, Liberty Island, Ellis Island, Arlington, Tomb of the Unknown Soldier, Vietnam Veterans Memorial, Korean War Veterans Memorial, World War II Memorial, Martin Luther King Jr Memorial, Franklin Delano Roosevelt Memorial, National Mall, Smithsonian, National Archives, Library of Congress, Supreme Court, Pentagon, Camp David, Air Force One, Marine One, Cadillac One, The Beast, Nuclear Football, Resolute Desk, Oval Office, Situation Room, Rose Garden, East Room, State Dining Room, Blue Room, Red Room, Green Room, Lincoln Bedroom, Queen's Bedroom, Treaty Room, Yellow Oval Room, Diplomatic Reception Room, Map Room, China Room, Vermeil Room, Library, Center Hall, Cross Hall, Entrance Hall, Grand Staircase, Family Dining Room, President's Dining Room, West Sitting Hall, East Sitting Hall, Center Hall, Yellow Oval Room

# Name a composer of film scores
John Williams, Hans Zimmer, Ennio Morricone, Bernard Herrmann, Max Steiner, Erich Wolfgang Korngold, Alfred Newman, Jerry Goldsmith, Elmer Bernstein, Henry Mancini, Maurice Jarre, Nino Rota, Lalo Schifrin, Quincy Jones, Danny Elfman, Howard Shore, James Horner, James Newton Howard, Alan Silvestri, Michael Giacchino, Alexandre Desplat, Thomas Newman, Randy Newman, Carter Burwell, Clint Mansell, Trent Reznor, Atticus Ross, Jonny Greenwood, Mica Levi, Hildur Gudnadottir, Ludwig Goransson, Justin Hurwitz, Nicholas Britell, Kris Bowers, Terence Blanchard, Rachel Portman, Anne Dudley, Rachel Portman, Debbie Wiseman, Ilan Eshkeri, Dario Marianelli, Alberto Iglesias, Gabriel Yared, Patrick Doyle, George Fenton, Rachel Portman, Michael Nyman, Philip Glass, Steve Reich, John Adams, Arvo Part, Max Richter, Olafur Arnalds, Nils Frahm, Johann Johannsson, Jonny Greenwood, Radiohead, Clint Mansell, Mogwai, Godspeed You Black Emperor, Explosions in the Sky, Sigur Ros, Brian Eno, Vangelis, Tangerine Dream, Giorgio Moroder, Wendy Carlos, Isao Tomita, Kitaro, Yanni, Enya, Loreena McKennitt, Dead Can Dance, Lisa Gerrard, Hans Zimmer, Harry Gregson Williams, Steve Jablonsky, Ramin Djawadi, Bear McCreary, Blake Neely, Jeff Russo, Siddhartha Khosla, Natalie Holt, Ludwig Goransson, Joseph Shirley, Christophe Beck, Michael Giacchino, Michael Giacchino, Michael Giacchino

# Name a pop star
Taylor Swift, Beyonce, Madonna, Michael Jackson, Prince, Whitney Houston, Mariah Carey, Britney Spears, Christina Aguilera, Justin Timberlake, Justin Bieber, Ariana Grande, Lady Gaga, Rihanna, Katy Perry, Adele, Ed Sheeran, Bruno Mars, The Weeknd, Drake, Kanye West, Jay Z, Eminem, Snoop Dogg, Dr Dre, Ice Cube, Tupac, Notorious BIG, Nas, Jay Z, Missy Elliott, Lauryn Hill, Alicia Keys, Usher, Chris Brown, Ne Yo, John Legend, Alicia Keys, Pink, Kelly Clarkson, Carrie Underwood, Taylor Swift, Miley Cyrus, Selena Gomez, Demi Lovato, Jonas Brothers, One Direction, Harry Styles, Niall Horan, Liam Payne, Louis Tomlinson, Zayn Malik, Fifth Harmony, Little Mix, Spice Girls, Backstreet Boys, NSYNC, New Kids on the Block, Boyz II Men, TLC, Destiny's Child, En Vogue, SWV, Salt N Pepa, Run DMC, Beastie Boys, Public Enemy, NWA, Wu Tang Clan, Outkast, A Tribe Called Quest, De La Soul, Digable Planets, Fugees, Black Eyed Peas, Outkast, Missy Elliott, Timbaland, Pharrell, Neptunes, Daft Punk, Justice, Chemical Brothers, Fatboy Slim, Moby, Bjork, Radiohead, Coldplay, U2, REM, Nirvana, Pearl Jam, Soundgarden, Alice in Chains, Stone Temple Pilots, Foo Fighters, Green Day, Blink 182, Sum 41, Good Charlotte, Simple Plan, Avril Lavigne, Paramore, Fall Out Boy, Panic at the Disco, My Chemical Romance, Twenty One Pilots, Imagine Dragons, Maroon 5, OneRepublic, The Killers, Arctic Monkeys, Muse, Radiohead, Oasis, Blur, Pulp, Suede, The Verve, Travis, Coldplay, Keane, Snow Patrol, Franz Ferdinand, Kaiser Chiefs, Razorlight, The Libertines, The Strokes, Yeah Yeah Yeahs, Interpol, TV on the Radio, Arcade Fire, Vampire Weekend, MGMT, Passion Pit, Foster the People, Fun, Of Monsters and Men, Mumford and Sons, The Lumineers, Hozier, Lord Huron, Bon Iver, Fleet Foxes, Iron and Wine, Sufjan Stevens, Joanna Newsom, Neutral Milk Hotel, Arcade Fire, LCD Soundsystem, Daft Punk, Justice, Phoenix, Air, Daft Punk, Justice, Cassius, Modjo, Stardust, Alan Braxe, Fred Falke, Breakbot, Kavinsky, College, M83, Empire of the Sun, MGMT, Tame Impala, Pond, King Gizzard, Unknown Mortal Orchestra, Mac DeMarco, Homeshake, Mild High Club, Crumb, Men I Trust, Beach House, Mazzy Star, Cocteau Twins, Slowdive, My Bloody Valentine, Ride, Lush, Chapterhouse, Pale Saints, Curve, Curve, Curve

# Name a Harry Potter character
Harry Potter, Hermione Granger, Ron Weasley, Albus Dumbledore, Severus Snape, Lord Voldemort, Draco Malfoy, Rubeus Hagrid, Minerva McGonagall, Sirius Black, Remus Lupin, Neville Longbottom, Luna Lovegood, Ginny Weasley, Fred Weasley, George Weasley, Molly Weasley, Arthur Weasley, Bellatrix Lestrange, Lucius Malfoy, Narcissa Malfoy, Peter Pettigrew, Dobby, Kreacher, Hedwig, Fawkes, Buckbeak, Crookshanks, Nearly Headless Nick, Peeves, Moaning Myrtle, Cho Chang, Cedric Diggory, Viktor Krum, Fleur Delacour, Nymphadora Tonks, Kingsley Shacklebolt, Mad Eye Moody, Alastor Moody, Dolores Umbridge, Cornelius Fudge, Rufus Scrimgeour, Horace Slughorn, Gilderoy Lockhart, Quirinus Quirrell, Gellert Grindelwald, Newt Scamander, Tina Goldstein, Queenie Goldstein, Jacob Kowalski, Credence Barebone, Nagini, Fenrir Greyback, Antonin Dolohov, Barty Crouch, Ludo Bagman, Rita Skeeter, Xenophilius Lovegood, Aberforth Dumbledore, Ariana Dumbledore, James Potter, Lily Potter, Petunia Dursley, Vernon Dursley, Dudley Dursley, Marge Dursley, Argus Filch, Mrs Norris, Firenze, Bane, Magorian, Griphook, Bogrod, Ollivander, Madam Rosmerta, Madam Pomfrey, Professor Sprout, Professor Flitwick, Professor Trelawney, Professor Binns, Professor Vector, Professor Sinistra, Professor Burbage, Charity Burbage, Wilkie Twycross, Pius Thicknesse, Yaxley, Travers, Mulciber, Avery, Crabbe, Goyle, Pansy Parkinson, Blaise Zabini, Millicent Bulstrode, Theodore Nott, Dean Thomas, Seamus Finnigan, Lavender Brown, Parvati Patil, Padma Patil, Cormac McLaggen, Romilda Vane, Katie Bell, Alicia Spinnet, Angelina Johnson, Oliver Wood, Lee Jordan, Colin Creevey, Dennis Creevey, Justin Finch Fletchley, Ernie Macmillan, Hannah Abbott, Susan Bones, Zacharias Smith, Marietta Edgecombe, Terry Boot, Michael Corner, Anthony Goldstein, Penelope Clearwater, Percy Weasley, Bill Weasley, Charlie Weasley, Andromeda Tonks, Teddy Lupin, Scorpius Malfoy, Albus Severus Potter, James Sirius Potter, Lily Luna Potter, Rose Granger Weasley, Hugo Granger Weasley, Delphi, Delphini

# Name a Lord of the Rings character
Frodo, Samwise Gamgee, Gandalf, Aragorn, Legolas, Gimli, Boromir, Merry, Pippin, Gollum, Sauron, Saruman, Galadriel, Elrond, Arwen, Bilbo Baggins, Thorin Oakenshield, Smaug, Balrog, Witch King, Nazgul, Ringwraith, Shelob, Treebeard, Tom Bombadil, Goldberry, Eowyn, Eomer, Theoden, Denethor, Faramir, Boromir, Isildur, Elendil, Gil galad, Celebrimbor, Celebrían, Celeborn, Haldir, Glorfindel, Radagast, Beorn, Bard, Thranduil, Tauriel, Azog, Bolg, Gothmog, Mouth of Sauron, Grima Wormtongue, Sharkey, Lotho, Lobelia, Rosie Cotton, Farmer Maggot, Barliman Butterbur, Bill Ferny, Harry Goatleaf, Nob, Bob, Bill the Pony, Shadowfax, Asfaloth, Gwaihir, Landroval, Meneldor, Quickbeam, Skinbark, Leaflock, Fangorn, Entwife, Goldberry, Tom Bombadil, Old Man Willow, Barrow wight, Fatty Bolger, Fredegar Bolger, Diamond Took, Pearl Took, Pimpernel Took, Pervinca Took, Paladin Took, Eglantine Banks, Esmeralda Took, Saradoc Brandybuck, Merimac Brandybuck, Gorbadoc Brandybuck, Rorimac Brandybuck, Primula Brandybuck, Drogo Baggins, Bungo Baggins, Belladonna Took, Gerontius Took, Bandobras Took, Bullroarer Took, Isengrim Took, Isumbras Took, Fortinbras Took, Ferumbras Took

# Name a Simpsons character
Homer Simpson, Marge Simpson, Bart Simpson, Lisa Simpson, Maggie Simpson, Ned Flanders, Mr Burns, Waylon Smithers, Krusty the Clown, Sideshow Bob, Moe Szyslak, Barney Gumble, Apu, Chief Wiggum, Ralph Wiggum, Milhouse, Nelson Muntz, Principal Skinner, Superintendent Chalmers, Groundskeeper Willie, Comic Book Guy, Otto, Disco Stu, Lionel Hutz, Troy McClure, Dr Hibbert, Dr Nick, Reverend Lovejoy, Helen Lovejoy, Ned Flanders, Rod Flanders, Todd Flanders, Maude Flanders, Edna Krabappel, Mrs Krabappel, Lunchlady Doris, Groundskeeper Willie, Hans Moleman, Jasper, Abe Simpson, Patty Bouvier, Selma Bouvier, Jacqueline Bouvier, Mona Simpson, Herb Powell, Clancy Wiggum, Sarah Wiggum, Eddie, Lou, Snake, Jimbo, Kearney, Dolph, Database, Martin Prince, Sherri, Terri, Üter, Wendell, Lewis, Richard, Janey, Allison Taylor, Ralph, Milhouse, Nelson, Bart, Lisa, Maggie, Homer, Marge, Santa's Little Helper, Snowball, Santa Little Helper, Itchy, Scratchy, Poochie, Radioactive Man, Fallout Boy, Bumblebee Man, Rainier Wolfcastle, McBain, Troy McClure, Lionel Hutz, Blue Haired Lawyer, Lindsey Naegle, Cookie Kwan, Gil Gunderson, Crazy Cat Lady, Eleanor Abernathy, Sideshow Mel, Sideshow Raheem, Krusty, Bob, Cecil Terwilliger, Francesca Terwilliger, Gino Terwilliger, Birch Barlow, Kent Brockman, Scott Christian, Arnie Pie, Bill and Marty, Bumblebee Man, Duffman, Duff Man, Professor Frink, Comic Book Guy, Jeff Albertson, Agnes Skinner, Seymour Skinner, Armin Tamzarian, Chalmers, Leopold, Superintendent, Willie, Groundskeeper Willie, Doris, Lunchlady Doris, Lunchlady Dora, Lunchlady Doris

# Name a Minecraft mob
Creeper, Zombie, Skeleton, Spider, Enderman, Ghast, Blaze, Wither, Ender Dragon, Slime, Magma Cube, Witch, Villager, Iron Golem, Snow Golem, Wolf, Cat, Ocelot, Horse, Donkey, Mule, Llama, Pig, Cow, Sheep, Chicken, Rabbit, Fox, Bee, Panda, Polar Bear, Turtle, Dolphin, Squid, Glow Squid, Cod, Salmon, Pufferfish, Tropical Fish, Axolotl, Goat, Frog, Tadpole, Allay, Warden, Piglin, Piglin Brute, Hoglin, Zoglin, Strider, Zombified Piglin, Zombie Villager, Husk, Drowned, Stray, Wither Skeleton, Cave Spider, Silverfish, Endermite, Shulker, Phantom, Vex, Evoker, Vindicator, Pillager, Ravager, Illusioner, Elder Guardian, Guardian, Bat, Parrot, Wandering Trader, Trader Llama, Sniffer, Camel, Armadillo, Breeze, Bogged, Creaking, Happy Ghast, Copper Golem, Zombie Horse, Skeleton Horse, Mule, Llama, Trader Llama, Mooshroom, Brown Mooshroom, Red Mooshroom, Killer Bunny, Toast, Johnny, Giant, Illusioner, Agent, NPC, Old Villager, Old Zombie Villager, Zombie Pigman, Wither Boss, Ender Dragon, Elder Guardian, Warden, Breeze, Bogged, Creaking

# Name a chess opening
Sicilian Defense, French Defense, Caro Kann, Ruy Lopez, Italian Game, Queen's Gambit, King's Gambit, English Opening, Reti Opening, King's Indian, Nimzo Indian, Queen's Indian, Grunfeld, Dutch Defense, Scandinavian Defense, Alekhine Defense, Pirc Defense, Modern Defense, Benoni, Benko Gambit, Budapest Gambit, Slav Defense, Semi Slav, Tarrasch Defense, Albin Countergambit, Chigorin Defense, Baltic Defense, Elephant Gambit, Latvian Gambit, Elephant Gambit, Vienna Game, Scotch Game, Four Knights, Petrov Defense, Philidor Defense, Two Knights Defense, Evans Gambit, King's Gambit Accepted, King's Gambit Declined, Bishop's Opening, Center Game, Danish Gambit, Goring Gambit, Halloween Gambit, Stafford Gambit, Englund Gambit, Budapest, Benko, Blumenfeld Gambit, Catalan, Colle System, London System, Torre Attack, Trompowsky, Blackmar Diemer, Blackmar-Diemer Gambit, Bird Opening, Orangutan, Sokolsky, Polish Opening, Larsen's Opening, Nimzo Larsen, King's Indian Attack, King's Fianchetto, Hippopotamus, Owen Defense, St George Defense, Barnes Defense, Ware Defense, Creepy Crawly, Global Opening, Sodium Attack, Amar Opening, Anderssen Opening, Van Geet Opening, Dunst Opening, Clemenz Opening, Saragossa Opening, Mieses Opening, Ware Opening, Barnes Opening, Grob Opening, Spike Opening, Polish, Sokolsky, Orangutan, Hunt Opening, Koola Klub, Formation, Crab Opening, Creepy Crawly Formation, Hippo, Rat Defense, Czech Defense, Pirc, Modern, Lion Defense, Hippopotamus Defense, Owen, St George, Barnes, Ware, Grob, Spike, Borg, Basman, Global, Sodium, Amar, Anderssen, Van Geet, Dunst, Clemenz, Saragossa, Mieses, Ware, Barnes, Grob, Spike

# Name a yoga pose
Downward Dog, Upward Dog, Child's Pose, Warrior I, Warrior II, Warrior III, Tree Pose, Mountain Pose, Cobra, Cat Cow, Bridge Pose, Plank, Side Plank, Crow Pose, Headstand, Shoulderstand, Lotus, Half Lotus, Corpse Pose, Savasana, Triangle, Extended Triangle, Reverse Warrior, Humble Warrior, Chair Pose, Eagle Pose, Dancer Pose, Camel Pose, Bow Pose, Wheel Pose, Fish Pose, Pigeon Pose, King Pigeon, Frog Pose, Garland Pose, Squat, Goddess Pose, Happy Baby, Reclined Bound Angle, Supine Twist, Seated Twist, Half Lord of the Fishes, Revolved Triangle, Revolved Side Angle, Side Angle, Extended Side Angle, Pyramid Pose, Standing Forward Fold, Seated Forward Fold, Wide Legged Forward Fold, Head to Knee, Cow Face, Bound Angle, Butterfly, Hero Pose, Thunderbolt, Staff Pose, Boat Pose, Locust, Sphinx, Seal Pose, Puppy Pose, Dolphin Pose, Forearm Stand, Handstand, Crow, Side Crow, Flying Crow, Eight Angle, Firefly, Peacock, Scale Pose, Tortoise, Sleeping Tortoise, Embryo, Wind Relieving, Knees to Chest, Legs Up the Wall, Supported Bridge, Supported Fish, Supported Child, Restorative, Yin Yoga, Yoga Nidra, Sun Salutation, Moon Salutation, Cat Pose, Cow Pose, Tabletop, Bird Dog, Dead Bug, Hollow Hold, Superman, Cobra, Sphinx, Seal, Locust, Bow, Camel, Wheel, Bridge, Shoulderstand, Plow, Ear Pressure, Headstand, Handstand, Forearm Balance, Crow, Side Crow, Crane, Flying Pigeon, Fallen Triangle, Revolved Half Moon, Half Moon, Sugarcane, Standing Split, Standing Hand to Big Toe, Bird of Paradise, Firefly, Dragonfly, Eight Angle, Compass, Pendant, Scale, Peacock, Tortoise, Sleeping Vishnu, Yogi Squat, Garland, Frog, Happy Baby, Reclined Pigeon, Eye of the Needle, Thread the Needle, Puppy, Melting Heart, Anahatasana, Extended Puppy, Dolphin, Forearm Plank, Side Forearm Plank, Wild Thing, Flip Dog, Fallen Angel, Humble Flamingo, Standing Figure Four, Dancer, Lord of the Dance, King Dancer, Standing Bow, Sugarcane, Bird of Paradise, Revolved Bird of Paradise, Standing Split, Monkey Pose, splits, Hanumanasana, Front Splits, Side Splits, Middle Splits, Compass, Pendant, Scale, Firefly, Dragonfly, Eight Angle, Baby Grasshopper, Grasshopper, Flying Splits, Fallen Angel, Wild Thing, Flip Dog, Side Plank, Forearm Side Plank, Visvamitrasana, Koundinyasana, Eka Pada Koundinyasana, Astavakrasana, Tittibhasana, Bakasana, Parsva Bakasana, Eka Pada Bakasana, Galavasana, Bhujapidasana, Tolasana, Utthita Hasta Padangusthasana, Utthita Hasta Padangusthasana II, Utthita Hasta Padangusthasana III, Svarga Dvijasana, Durvasasana, Natarajasana, Virabhadrasana, Trikonasana, Ardha Chandrasana, Parivrtta Trikonasana, Parivrtta Ardha Chandrasana, Utthita Parsvakonasana, Parivrtta Parsvakonasana, Prasarita Padottanasana, Uttanasana, Padangusthasana, Padahastasana, Utkatasana, Garudasana, Vrksasana, Tadasana, Balasana, Savasana, Padmasana, Siddhasana, Sukhasana, Virasana, Vajrasana, Dandasana, Paschimottanasana, Janu Sirsasana, Baddha Konasana, Upavistha Konasana, Gomukhasana, Ardha Matsyendrasana, Marichyasana, Bharadvajasana, Matsyasana, Setu Bandha, Urdhva Dhanurasana, Ustrasana, Bhujangasana, Salabhasana, Dhanurasana, Halasana, Sarvangasana, Sirsasana, Pincha Mayurasana, Adho Mukha Vrksasana, Bakasana, Mayurasana, Kurmasana, Supta Kurmasana, Garbhasana, Ananda Balasana, Supta Baddha Konasana, Viparita Karani

# Name a winter Olympic sport
Alpine Skiing, Biathlon, Bobsleigh, Cross Country Skiing, Curling, Figure Skating, Freestyle Skiing, Ice Hockey, Luge, Nordic Combined, Short Track, Skeleton, Ski Jumping, Snowboarding, Speed Skating, Ski Mountaineering, Bobsled, Skeleton, Luge, Curling, Ice Hockey, Figure Skating, Speed Skating, Short Track Speed Skating, Alpine Skiing, Downhill, Super G, Giant Slalom, Slalom, Combined, Moguls, Aerials, Ski Cross, Halfpipe, Slopestyle, Big Air, Parallel Giant Slalom, Snowboard Cross, Snowboard Halfpipe, Snowboard Slopestyle, Snowboard Big Air, Snowboard Parallel, Ski Jumping, Nordic Combined, Cross Country, Biathlon, Bobsleigh, Skeleton, Luge, Curling, Ice Hockey, Figure Skating, Speed Skating, Short Track, Ski Mountaineering

# Name a pizza style
Neapolitan, New York Style, Chicago Deep Dish, Detroit Style, Sicilian, Grandma Pie, Roman, Roman al Taglio, St Louis, California Style, New Haven, Apizza, Greek Pizza, Tavern Style, Bar Pie, Thin Crust, Thick Crust, Stuffed Crust, Pan Pizza, Cast Iron, Focaccia Pizza, Pinsa, Pinsa Romana, Fugazzeta, Argentine Fugazzeta, Brazilian Pizza, Japanese Pizza, Okonomiyaki is not pizza, Turkish Pide, Lahmacun, Manakish, Coca, Coca de Recapte, Flammekueche, Tarte Flambee, Pissaladiere, Sfincione, Pizza Bianca, Pizza Marinara, Margherita, Marinara, Quattro Formaggi, Quattro Stagioni, Capricciosa, Diavola, Ortolana, Frutti di Mare, Prosciutto e Funghi, Hawaii, Hawaiian, Pepperoni, Meat Lovers, Veggie, Supreme, BBQ Chicken, Buffalo Chicken, White Pizza, Clam Pizza, Mashed Potato Pizza, Breakfast Pizza, Dessert Pizza, Chocolate Pizza, Fruit Pizza, Bagel Pizza, English Muffin Pizza, French Bread Pizza, Pita Pizza, Tortilla Pizza, Cauliflower Crust, Gluten Free Pizza, Keto Pizza, Cloud Bread Pizza, Portobello Pizza, Zucchini Pizza, Eggplant Pizza, Sweet Potato Pizza, Cauliflower Pizza, Chickpea Pizza, Socca Pizza, Farinata, Cecina, Tarte Flambee, Flammekueche, Pissaladiere, Lahmacun, Manakish, Pide, Sfincione, Fugazza, Fugazzeta, Provoleta, Muzza, Napolitana, Fugazzeta Rellena, Calzone, Stromboli, Panzerotti, Pizza Fritta, Montanara, Pizza al Taglio, Pizza Tonda, Pizza in Teglia, Pizza a Metro, Pizza Gourmet, Pizza Contemporanea, Pizza Verace, Pizza Napoletana STG, Pizza Romana, Pizza alla Pala, Scrocchiarella, Pinsa, Focaccia Barese, Focaccia Genovese, Recco Focaccia, Focaccia di Recco, Sfincione Palermitano, Sfincione Bagherese, Rianata, Pizzetta, Pizzetta Sfogliata, Pizza Fritta, Montanara Starita, Pizza Portafoglio, Pizza a Libretto, Pizza Wallet, Pizza Cone, Pizza Burger, Pizza Dog, Pizza Roll, Pizza Bagel, Pizza Pocket, Hot Pocket, Calzone, Stromboli, Panzerotto, Pizza Puff, Pizza Casserole, Pizza Dip, Pizza Soup, Pizza Pasta, Pizza Salad, Pizza Fries, Pizza Totchos, Pizza Nachos, Pizza Quesadilla, Pizza Taco, Pizza Empanada, Pizza Dumpling, Pizza Bao, Pizza Sushi, Pizza Ramen, Pizza Burger, Pizza Dog

# Name a coffee origin or roast
Light Roast, Medium Roast, Dark Roast, French Roast, Italian Roast, Espresso Roast, Breakfast Blend, House Blend, Blonde Roast, Cinnamon Roast, City Roast, Full City, Vienna Roast, New England Roast, Turkish Roast, Blonde, Medium Dark, Dark, Extra Dark, Single Origin, Blend, Arabica, Robusta, Liberica, Excelsa, Geisha, Bourbon, Typica, Caturra, Catuai, Pacamara, Maragogipe, SL28, SL34, Castillo, Colombia, Ethiopian Yirgacheffe, Ethiopian Sidamo, Ethiopian Harrar, Kenya AA, Tanzania Peaberry, Rwanda, Burundi, Uganda, Congo, Yemen Mocha, Sumatra Mandheling, Sumatra Lintong, Java, Sulawesi, Papua New Guinea, Hawaii Kona, Jamaica Blue Mountain, Guatemala Antigua, Costa Rica Tarrazu, Panama Boquete, Honduras, Nicaragua, El Salvador, Mexico Chiapas, Brazil Santos, Brazil Cerrado, Peru, Bolivia, Ecuador, Colombia Supremo, Colombia Excelso, Kenya, Tanzania, Malawi, Zambia, Zimbabwe, Cameroon, Ivory Coast, Togo, Ghana, Sierra Leone, Liberia, Angola, Madagascar, India Monsooned Malabar, India Mysore, India Robusta, Vietnam Robusta, Indonesia, Timor, Flores, Bali, Java, Sulawesi Toraja, Sumatra, Papua, Yemen, Ethiopia, Kenya AA, Blue Mountain, Kona, Geisha, Pacamara, Bourbon, Typica, Caturra, Catuai, Mundo Novo, Maragogipe, Pacas, Villa Sarchi, SL28, SL34, Ruiru 11, Batian, Castillo, Colombia, Tabi, Pink Bourbon, Yellow Bourbon, Orange Bourbon, Red Bourbon, Laurina, Maragogype, Pacamara, Ethiopian Heirloom, Gesha, Geisha, Wush Wush, Kurume, Rume Sudan, Sudan Rume, Java, Mocha, Harrar, Sidamo, Yirgacheffe, Limu, Guji, Jimma, Lekempti, Djimmah, Harrar Longberry, Sidama, Yirga Cheffe, Kochere, Gedeb, Aricha, Shakiso, Hambela, Bombe, Worka, Chelbesa, Kayon Mountain, Guji Uraga, Guji Shakiso, Guji Hambela, Guji Bombe, Guji Anasora, Guji Kercha, Guji Odo Shakiso

# Name a wine region
Bordeaux, Burgundy, Champagne, Rioja, Tuscany, Piedmont, Napa Valley, Sonoma, Willamette Valley, Mosel, Rheingau, Alsace, Loire, Rhone, Provence, Languedoc, Beaujolais, Chablis, Sancerre, Pouilly Fuisse, Chianti, Brunello, Barolo, Barbaresco, Amarone, Prosecco, Soave, Pinot Grigio, Montepulciano, Sicily, Etna, Priorat, Ribera del Duero, Rias Baixas, Sherry, Port, Madeira, Douro, Dao, Vinho Verde, Mendoza, Marlborough, Barossa, Hunter Valley, Margaret River, Stellenbosch, Finger Lakes, Columbia Valley, Walla Walla, Paso Robles, Santa Barbara, Santa Ynez, Russian River, Alexander Valley, Dry Creek, Oakville, Rutherford, Stags Leap, Howell Mountain, Mount Veeder, Diamond Mountain, Spring Mountain, Atlas Peak, Coombsville, Carneros, Anderson Valley, Santa Cruz Mountains, Livermore, Lodi, Amador, Sierra Foothills, Temecula, Texas Hill Country, Virginia, Finger Lakes, Long Island, Hudson Valley, Lake Erie, Lake Michigan Shore, Old Mission, Leelanau, Grand Valley, Snake River Valley, Columbia Gorge, Rogue Valley, Umpqua, Applegate, Red Mountain, Horse Heaven Hills, Yakima Valley, Wahluke Slope, Ancient Lakes, Lake Chelan, Puget Sound, Rattlesnake Hills, Snipes Mountain, Candy Mountain, Red Mountain, Horse Heaven, Yakima, Wahluke, Ancient Lakes, Lake Chelan, Puget Sound, Columbia Valley, Walla Walla, Willamette, Dundee Hills, Eola Amity, Yamhill Carlton, Ribbon Ridge, Chehalem Mountains, McMinnville, Van Duzer, Laurelwood District, Tualatin Hills, Lower Long Tom, Upper Willamette, Elkton, Red Hill Douglas County, Southern Oregon, Rogue, Umpqua, Applegate, Illinois Valley, Columbia Gorge, The Rocks, Milton Freewater, Walla Walla, Rocks District, SeVein, Blue Mountain, Milton Freewater, The Rocks District of Milton Freewater

# Name a university
Harvard, Yale, Princeton, Stanford, MIT, Oxford, Cambridge, Columbia, Chicago, Caltech, Berkeley, UCLA, Michigan, Penn, Cornell, Dartmouth, Brown, Duke, Northwestern, Johns Hopkins, NYU, USC, Notre Dame, Georgetown, Carnegie Mellon, Georgia Tech, UT Austin, Wisconsin, Illinois, Washington, Toronto, McGill, UBC, Imperial, LSE, UCL, Edinburgh, ETH Zurich, EPFL, Sorbonne, Heidelberg, Tokyo, Kyoto, Peking, Tsinghua, NUS, Melbourne, Sydney, ANU, Auckland, Trinity College Dublin, Leiden, Amsterdam, Delft, KU Leuven, Copenhagen, Lund, Uppsala, Helsinki, Oslo, Stockholm, Karolinska, Bologna, Padua, Pisa, Sapienza, Bocconi, Sciences Po, HEC, INSEAD, IE, ESADE, IESE, LBS, INSEAD, Wharton, Booth, Kellogg, Sloan, Haas, Tuck, Fuqua, Ross, Stern, Anderson, Darden, Johnson, Tepper, McCombs, Foster, Kelley, Kenan Flagler, Owen, Goizueta, McDonough, Carey, Olin, Simon, Scheller, Mendoza, McIntire, Fisher, Broad, Carlson, Kelley, Wisconsin, Illinois, Indiana, Purdue, Ohio State, Penn State, Michigan State, Minnesota, Iowa, Nebraska, Missouri, Kansas, Colorado, Arizona, Arizona State, Oregon, Oregon State, Washington State, Utah, BYU, Colorado State, New Mexico, Texas A&M, Texas Tech, Houston, Rice, SMU, Baylor, TCU, Oklahoma, Oklahoma State, Arkansas, LSU, Alabama, Auburn, Georgia, Florida, Florida State, Miami, Clemson, South Carolina, North Carolina, NC State, Virginia, Virginia Tech, Maryland, Pitt, West Virginia, Syracuse, Boston College, Boston University, Northeastern, Tufts, Brandeis, Wellesley, Smith, Mount Holyoke, Barnard, Vassar, Williams, Amherst, Swarthmore, Middlebury, Bowdoin, Colby, Bates, Hamilton, Colgate, Wesleyan, Trinity, Connecticut College, Skidmore, Sarah Lawrence, Bard, Bennington, Reed, Pomona, Claremont McKenna, Harvey Mudd, Scripps, Pitzer, Occidental, Pepperdine, Santa Clara, Loyola Marymount, San Diego, USD, SDSU, Cal Poly, UC Davis, UC Irvine, UC San Diego, UC Santa Barbara, UC Santa Cruz, UC Riverside, UC Merced, UC San Francisco, UCSF, Rockefeller, Scripps Research, Cold Spring Harbor, Woods Hole, Salk, Broad Institute, Whitehead, Janelia, Allen Institute

# Name a board game designer or classic
Klaus Teuber, Reiner Knizia, Uwe Rosenberg, Vlaada Chvatil, Antoine Bauza, Bruno Cathala, Matt Leacock, Donald X Vaccarino, Richard Garfield, Alan R Moon, Wolfgang Kramer, Michael Kiesling, Stefan Feld, Vital Lacerda, Simone Luciani, Daniele Tascini, Flaminia Brasini, Virginio Gigli, Shem Phillips, Jamey Stegmaier, Elizabeth Hargrave, Cole Wehrle, Leder Games, Root Designer, Cole Wehrle, Patrick Leder, Kyle Ferrin, Joshua Yearsley, Ryan Laukat, Ryan Laukat, Ryan Laukat, Isaac Childres, Gloomhaven, Frosthaven, Jaws of the Lion, Cephalofair, Isaac Childres, Rob Daviau, Pandemic Legacy, Risk Legacy, Seafall, Charterstone, Machi Koro, Dominion, Magic the Gathering, Pokemon TCG, Yu Gi Oh, Hearthstone, Marvel Champions, Arkham Horror LCG, Lord of the Rings LCG, Star Wars Destiny, KeyForge, Android Netrunner, Legend of the Five Rings, Game of Thrones LCG, Call of Cthulhu LCG, Warhammer, Warhammer 40k, Age of Sigmar, Kill Team, Necromunda, Blood Bowl, Dungeons and Dragons, Pathfinder, Call of Cthulhu, Vampire the Masquerade, Werewolf the Apocalypse, Mage the Ascension, Shadowrun, Cyberpunk, Traveller, GURPS, Fate, Powered by the Apocalypse, Blades in the Dark, Apocalypse World, Dungeon World, Monster of the Week, Masks, Urban Shadows, Monsterhearts, Night Witches, Bluebeard's Bride, Dream Askew, Dream Apart, Pasión de las Pasiones, Thirsty Sword Lesbians, Avatar Legends, Root RPG, Mouse Guard, Torchbearer, Burning Wheel, The One Ring, Adventures in Middle Earth, Star Wars RPG, Star Trek Adventures, Alien RPG, Blade Runner RPG, Tales from the Loop, Things from the Flood, Mutant Year Zero, Forbidden Lands, Vaesen, Coriolis, Symbaroum, Dragonbane, Forbidden Lands, Mutant Year Zero, Twilight 2000, Twilight 2013, Twilight 2000, Twilight 2000

# Name a knot
Bowline, Square Knot, Reef Knot, Clove Hitch, Figure Eight, Sheet Bend, Fisherman's Knot, Timber Hitch, Rolling Hitch, Trucker Hitch, Trucker's Hitch, Prusik, Blake's Hitch, Klemheist, Bachmann, Distel Hitch, French Prusik, Autoblock, Munter Hitch, Italian Hitch, Half Hitch, Two Half Hitches, Round Turn and Two Half Hitches, Anchor Hitch, Buntline Hitch, Midshipman's Hitch, Taut Line Hitch, Adjustable Grip Hitch, Highwayman's Hitch, Highwayman Hitch, Slip Knot, Noose, Hangman's Knot, Hangman's Noose, Overhand Knot, Overhand Loop, Figure Eight Loop, Figure Eight Follow Through, Figure Eight on a Bight, Alpine Butterfly, Butterfly Loop, Double Fisherman's, Triple Fisherman's, Double Overhand, Barrel Knot, Blood Knot, Surgeon's Knot, Surgeon's Loop, Water Knot, Tape Knot, Ring Bend, Zeppelin Bend, Hunter's Bend, Carrick Bend, Sheet Bend, Double Sheet Bend, Weaver's Knot, Becket Hitch, Becket Bend, Bowline on a Bight, Spanish Bowline, Portuguese Bowline, Yosemite Bowline, Cowboy Bowline, Eskimo Bowline, Kalmyk Loop, Cossack Knot, Artillery Loop, Manharness Hitch, Scaffold Hitch, Killick Hitch, Marline Hitch, Marlinespike Hitch, Rolling Hitch, Magnus Hitch, Icicle Hitch, Klemheist, Prusik, Bachmann Knot, Distel, Schwabisch, Valdotain Tresse, VT, French Prusik, Autoblock, Hedden Knot, Hedden, Hedden Hitch, Hedden Knot, Hedden, Hedden Hitch

# Name a fabric
Cotton, Silk, Wool, Linen, Polyester, Nylon, Denim, Leather, Suede, Velvet, Satin, Chiffon, Lace, Tweed, Flannel, Corduroy, Cashmere, Mohair, Alpaca, Angora, Hemp, Jute, Rayon, Spandex, Lycra, Acrylic, Fleece, Polar Fleece, Gore Tex, Kevlar, Canvas, Burlap, Muslin, Organza, Tulle, Taffeta, Brocade, Damask, Jacquard, Chenille, Terrycloth, Seersucker, Gingham, Chambray, Oxford, Poplin, Percale, Sateen, Batiste, Voile, Lawn, Calico, Chintz, Toile, Madras, Ikat, Batik, Tartan, Plaid, Houndstooth, Herringbone, Argyle, Paisley, Camouflage, Camo, Ripstop, Ballistic Nylon, Cordura, Neoprene, Vinyl, PVC, Faux Leather, Pleather, Ultrasuede, Microfiber, Microfibre, Bamboo Fabric, Modal, Tencel, Lyocell, Cupro, Acetate, Triacetate, Olefin, Polypropylene, Polyethylene, Elastane, Spandex, Lycra, Rubber, Latex, Fur, Faux Fur, Shearling, Sheepskin, Cowhide, Calfskin, Lambskin, Goatskin, Deerskin, Buckskin, Elk Hide, Buffalo Hide, Ostrich Leather, Alligator Leather, Crocodile Leather, Snake Skin, Lizard Skin, Stingray Leather, Shark Skin, Fish Leather, Salmon Leather, Eel Skin, Frog Skin, Toad Skin

# Name a metal or alloy
Gold, Silver, Iron, Copper, Aluminum, Steel, Bronze, Brass, Tin, Lead, Zinc, Nickel, Titanium, Platinum, Palladium, Tungsten, Chromium, Manganese, Cobalt, Magnesium, Mercury, Uranium, Plutonium, Thorium, Radium, Beryllium, Lithium, Sodium, Potassium, Calcium, Barium, Strontium, Cesium, Rubidium, Gallium, Indium, Thallium, Germanium, Silicon, Arsenic, Antimony, Bismuth, Cadmium, Vanadium, Niobium, Tantalum, Molybdenum, Rhenium, Osmium, Iridium, Rhodium, Ruthenium, Hafnium, Zirconium, Yttrium, Scandium, Lanthanum, Cerium, Neodymium, Samarium, Europium, Gadolinium, Terbium, Dysprosium, Holmium, Erbium, Thulium, Ytterbium, Lutetium, Pewter, Electrum, Sterling Silver, White Gold, Rose Gold, Yellow Gold, Stainless Steel, Carbon Steel, Cast Iron, Wrought Iron, Pig Iron, Damascus Steel, Tool Steel, Spring Steel, High Speed Steel, Maraging Steel, Weathering Steel, Corten, Galvanized Steel, Tinplate, Terne, Solder, Pewter, Britannia Metal, Type Metal, Wood's Metal, Rose's Metal, Field's Metal, Galinstan, NaK, Amalgam, Dental Amalgam, Duralumin, Magnalium, Zamak, Pot Metal, Babbitt, Bearing Metal, Muntz Metal, Naval Brass, Admiralty Brass, Cartridge Brass, Gilding Metal, Nordic Gold, Aluminum Bronze, Silicon Bronze, Phosphor Bronze, Beryllium Copper, Cupronickel, Monel, Inconel, Hastelloy, Stellite, Nichrome, Constantan, Manganin, Invar, Kovar, Elinvar, Nitinol, Shape Memory Alloy, Superalloy, Waspaloy, Rene, CMSX, Mar M, Incoloy, Haynes, Tribaloy, Stellite, Colmonoy, Deloro, Wallex, Stoodite, Stoodite, Stoodite

# Name a gemstone or mineral
Diamond, Ruby, Sapphire, Emerald, Amethyst, Topaz, Opal, Pearl, Jade, Garnet, Turquoise, Aquamarine, Peridot, Citrine, Moonstone, Lapis Lazuli, Onyx, Agate, Jasper, Quartz, Rose Quartz, Smoky Quartz, Amethyst, Citrine, Ametrine, Prasiolite, Chalcedony, Carnelian, Sard, Sardonyx, Bloodstone, Chrysoprase, Chrysocolla, Malachite, Azurite, Lapis, Sodalite, Labradorite, Spectrolite, Sunstone, Amazonite, Orthoclase, Microcline, Albite, Oligoclase, Andesine, Labradorite, Bytownite, Anorthite, Orthoclase, Sanidine, Adularia, Moonstone, Sunstone, Amazonite, Labradorite, Spectrolite, Andesine, Oligoclase, Albite, Anorthite, Bytownite, Microcline, Orthoclase, Sanidine, Adularia, Obsidian, Apache Tear, Snowflake Obsidian, Mahogany Obsidian, Rainbow Obsidian, Gold Sheen Obsidian, Silver Sheen Obsidian, Fire Obsidian, Peacock Obsidian, Velvet Obsidian, Midnight Lace Obsidian, Pumpkin Obsidian, Spiderweb Obsidian, Snowflake, Mahogany, Rainbow, Gold Sheen, Silver Sheen, Fire, Peacock, Velvet, Midnight Lace, Pumpkin, Spiderweb, Flint, Chert, Jasper, Agate, Chalcedony, Carnelian, Sard, Onyx, Sardonyx, Bloodstone, Heliotrope, Chrysoprase, Prase, Plasma, Chrysocolla, Gem Silica, Chrysocolla Chalcedony, Petrified Wood, Fossil Coral, Dinosaur Bone, Turritella Agate, Montana Agate, Lake Superior Agate, Botswana Agate, Crazy Lace Agate, Blue Lace Agate, Fire Agate, Iris Agate, Moss Agate, Dendritic Agate, Plume Agate, Tube Agate, Fortification Agate, Eye Agate, Banded Agate, Condor Agate, Laguna Agate, Coyamito Agate, Agua Nueva Agate, Moctezuma Agate, Fairburn Agate, Dryhead Agate, Teepee Canyon Agate, Holley Blue Agate, Ellensburg Blue, Graveyard Point Plume, Stinking Water Plume, Carey Plume, Graveyard Point, Stinking Water, Carey, Graveyard Point Plume Agate

# Name a weather word
Rain, Snow, Hail, Sleet, Fog, Mist, Drizzle, Thunder, Lightning, Hurricane, Tornado, Typhoon, Cyclone, Blizzard, Drought, Flood, Heatwave, Frost, Dew, Ice, Black Ice, Freezing Rain, Graupel, Soft Hail, Snow Pellets, Ice Pellets, Diamond Dust, Snow Grains, Ice Crystals, Virga, Waterspout, Dust Devil, Whirlwind, Derecho, Downburst, Microburst, Macroburst, Gustnado, Landspout, Fire Whirl, Steam Devil, Snow Devil, Haboob, Dust Storm, Sandstorm, Squall, Gale, Storm, Tempest, Monsoon, Trade Wind, Westerlies, Polar Vortex, Jet Stream, El Nino, La Nina, ENSO, Indian Ocean Dipole, Madden Julian Oscillation, Atmospheric River, Pineapple Express, Nor'easter, Alberta Clipper, Colorado Low, Panhandle Hook, Gulf Low, Bomb Cyclone, Polar Low, Medicane, Subtropical Storm, Tropical Depression, Tropical Storm, Category 1, Category 2, Category 3, Category 4, Category 5, EF0, EF1, EF2, EF3, EF4, EF5, Fujita Scale, Enhanced Fujita, Saffir Simpson, Beaufort Scale, Heat Index, Wind Chill, Humidex, Dew Point, Relative Humidity, Barometric Pressure, Millibar, Hectopascal, Isobar, Front, Cold Front, Warm Front, Occluded Front, Stationary Front, Dry Line, Trough, Ridge, High Pressure, Low Pressure, Anticyclone, Cyclone, Extratropical Cyclone, Mid Latitude Cyclone, Polar Front, ITCZ, Intertropical Convergence Zone, Doldrums, Horse Latitudes, Roaring Forties, Furious Fifties, Screaming Sixties, Chinook, Foehn, Santa Ana, Mistral, Sirocco, Harmattan, Khamsin, Bora, Gregale, Levanter, Tramontane, Libeccio, Ostro, Maestro, Meltemi, Etesian, Pampero, Zonda, Williwaw, Katabatic Wind, Anabatic Wind, Sea Breeze, Land Breeze, Valley Breeze, Mountain Breeze, Glacier Wind, Fall Wind, Drainage Wind

# Name a unit of measurement
Meter, Kilometer, Centimeter, Millimeter, Mile, Yard, Foot, Inch, Light Year, Parsec, Astronomical Unit, Nautical Mile, Fathom, League, Furlong, Chain, Rod, Pole, Perch, Link, Hand, Cubit, Span, Palm, Digit, Barleycorn, Point, Pica, Thou, Mil, Micron, Nanometer, Angstrom, Fermi, Planck Length, Gram, Kilogram, Milligram, Microgram, Ton, Tonne, Pound, Ounce, Stone, Hundredweight, Grain, Carat, Dram, Scruple, Pennyweight, Troy Ounce, Troy Pound, Slug, Atomic Mass Unit, Dalton, Liter, Milliliter, Gallon, Quart, Pint, Cup, Fluid Ounce, Tablespoon, Teaspoon, Gill, Peck, Bushel, Barrel, Hogshead, Firkin, Kilderkin, Tun, Pipe, Butt, Puncheon, Tierce, Rundlet, Second, Minute, Hour, Day, Week, Fortnight, Month, Year, Decade, Century, Millennium, Jiffy, Shake, Svedberg, Kelvin, Celsius, Fahrenheit, Rankine, Reaumur, Delisle, Newton, Romer, Joule, Calorie, Kilocalorie, BTU, Therm, Erg, Electronvolt, Watt, Horsepower, Kilowatt, Megawatt, Volt, Ampere, Ohm, Siemens, Farad, Henry, Weber, Tesla, Gauss, Maxwell, Oersted, Coulomb, Becquerel, Curie, Gray, Sievert, Rad, Rem, Roentgen, Hertz, RPM, Knot, Mach, Beaufort, Richter, Moment Magnitude, Decibel, Phon, Sone, Candela, Lumen, Lux, Foot Candle, Nit, Stilb, Lambert, Apostilb, Talbot, Pascal, Bar, Atmosphere, Torr, PSI, Millimeter of Mercury, Inch of Mercury, Millibar, Barye, Pieze, Newton per Square Meter, Dyne, Poundal, Kilogram Force, Kip, Ton Force, Mole, Equivalent, Faraday, Einstein, Katal, Enzyme Unit, International Unit, pH, pOH, Proof, ABV, Brix, Plato, Baume, API Gravity, Specific Gravity, Density, Viscosity, Poise, Stokes, Reynolds Number, Mach Number, Froude Number, Weber Number, Nusselt Number, Prandtl Number, Grashof Number, Rayleigh Number, Peclet Number, Sherwood Number, Schmidt Number, Lewis Number, Biot Number, Fourier Number, Stanton Number, Euler Number, Cauchy Number, Strouhal Number, Knudsen Number, Damkohler Number, Arrhenius Number, Bodenstein Number, Brinkman Number, Capillary Number, Deborah Number, Eckert Number, Ekman Number, Galilei Number, Graetz Number, Laplace Number, Ohnesorge Number, Suratman Number, Morton Number, Eotvos Number, Bond Number, Archimedes Number, Atwood Number, Bejan Number, Bingham Number, Blake Number, Bodenstein Number

# Name a vitamin or nutrient
Vitamin A, Vitamin B1, Vitamin B2, Vitamin B3, Vitamin B5, Vitamin B6, Vitamin B7, Vitamin B9, Vitamin B12, Vitamin C, Vitamin D, Vitamin E, Vitamin K, Thiamine, Riboflavin, Niacin, Pantothenic Acid, Pyridoxine, Biotin, Folate, Folic Acid, Cobalamin, Ascorbic Acid, Retinol, Calciferol, Tocopherol, Phylloquinone, Menquinone, Calcium, Iron, Magnesium, Phosphorus, Potassium, Sodium, Zinc, Copper, Manganese, Selenium, Iodine, Chromium, Molybdenum, Fluoride, Chloride, Sulfur, Cobalt, Boron, Silicon, Vanadium, Nickel, Tin, Arsenic, Aluminum, Lead, Cadmium, Mercury, Protein, Carbohydrate, Fat, Fiber, Omega 3, Omega 6, Omega 9, DHA, EPA, ALA, Linoleic Acid, Oleic Acid, Saturated Fat, Unsaturated Fat, Trans Fat, Cholesterol, Glucose, Fructose, Sucrose, Lactose, Maltose, Starch, Glycogen, Cellulose, Pectin, Inulin, Resistant Starch, Amino Acid, Essential Amino Acid, Histidine, Isoleucine, Leucine, Lysine, Methionine, Phenylalanine, Threonine, Tryptophan, Valine, Alanine, Arginine, Asparagine, Aspartic Acid, Cysteine, Glutamic Acid, Glutamine, Glycine, Proline, Serine, Tyrosine, Collagen, Keratin, Elastin, Hemoglobin, Myoglobin, Insulin, Glucagon, Cortisol, Adrenaline, Dopamine, Serotonin, Melatonin, Oxytocin, Endorphin, Testosterone, Estrogen, Progesterone, Thyroxine, Calcitonin, Parathyroid Hormone, Growth Hormone, Prolactin, FSH, LH, ACTH, ADH, Aldosterone, Renin, Erythropoietin, Thrombopoietin, Leptin, Ghrelin, CCK, Secretin, Gastrin, Motilin, VIP, Somatostatin, Substance P, Neuropeptide Y, BDNF, NGF, IGF, EGF, FGF, PDGF, TGF, VEGF, TNF, Interleukin, Interferon, Complement, Antibody, Immunoglobulin, IgA, IgD, IgE, IgG, IgM

# Name a constellation or star
Orion, Sirius, Betelgeuse, Rigel, Polaris, Vega, Altair, Deneb, Antares, Arcturus, Capella, Procyon, Aldebaran, Spica, Regulus, Pollux, Castor, Fomalhaut, Achernar, Canopus, Alpha Centauri, Proxima Centauri, Barnard's Star, Wolf 359, Lalande 21185, Sirius B, Van Maanen's Star, 61 Cygni, Epsilon Eridani, Tau Ceti, 40 Eridani, Groombridge 34, Lacaille 9352, Ross 128, Ross 154, Ross 248, DX Cancri, Gliese 581, Gliese 667, TRAPPIST 1, Kepler 186, Kepler 452, HD 209458, 51 Pegasi, 55 Cancri, Upsilon Andromedae, Tau Bootis, 70 Virginis, 47 Ursae Majoris, 14 Herculis, HD 189733, WASP 12, WASP 17, WASP 19, HAT P 7, CoRoT 7, Kepler 10, Kepler 22, Kepler 62, Kepler 69, Kepler 186f, Kepler 452b, Proxima b, TRAPPIST 1e, TRAPPIST 1f, TRAPPIST 1g, Andromeda Galaxy, Milky Way, Large Magellanic Cloud, Small Magellanic Cloud, Triangulum Galaxy, Whirlpool Galaxy, Sombrero Galaxy, Pinwheel Galaxy, Cartwheel Galaxy, Tadpole Galaxy, Antennae Galaxies, Mice Galaxies, Cigar Galaxy, Bode's Galaxy, Black Eye Galaxy, Sunflower Galaxy, Sculptor Galaxy, Southern Pinwheel, Fireworks Galaxy, Coma Pinwheel, Needle Galaxy, Silver Coin Galaxy, Silver Dollar Galaxy, Hockey Stick Galaxies, Mice, Antennae, Tadpole, Cartwheel, Whirlpool, Sombrero, Pinwheel, Andromeda, Triangulum, Magellanic, Sagittarius Dwarf, Canis Major Dwarf, Ursa Major Dwarf, Draco Dwarf, Sextans Dwarf, Sculptor Dwarf, Fornax Dwarf, Leo I, Leo II, Carina Dwarf, Ursa Minor Dwarf, Bootes Dwarf, Hercules Dwarf, Pisces Dwarf, Phoenix Dwarf, Tucana Dwarf, Cetus Dwarf, Aquarius Dwarf, Pegasus Dwarf, Cassiopeia Dwarf, Andromeda Dwarf, Triangulum Dwarf, NGC 147, NGC 185, NGC 205, M32, M110, IC 10, IC 1613, WLM, Leo A, Leo T, Phoenix, Tucana, Cetus, Aquarius, Pegasus, Andromeda I, Andromeda II, Andromeda III, Andromeda V, Andromeda VI, Andromeda VII, Andromeda IX, Andromeda X, Andromeda XI, Andromeda XII, Andromeda XIII, Andromeda XIV, Andromeda XV, Andromeda XVI, Andromeda XVII, Andromeda XVIII, Andromeda XIX, Andromeda XX, Andromeda XXI, Andromeda XXII, Andromeda XXIII, Andromeda XXIV, Andromeda XXV, Andromeda XXVI, Andromeda XXVII, Andromeda XXVIII, Andromeda XXIX

# Name a chemical or household substance
Water, Salt, Sugar, Vinegar, Baking Soda, Baking Powder, Bleach, Ammonia, Alcohol, Ethanol, Methanol, Acetone, Hydrogen Peroxide, Rubbing Alcohol, Isopropyl Alcohol, Glycerin, Glycerol, Soap, Detergent, Dish Soap, Laundry Detergent, Fabric Softener, Starch, Cornstarch, Flour, Yeast, Oil, Olive Oil, Vegetable Oil, Butter, Milk, Cream, Honey, Maple Syrup, Corn Syrup, Molasses, Vanilla, Cinnamon, Pepper, Salt, MSG, Soy Sauce, Worcestershire, Ketchup, Mustard, Mayonnaise, Hot Sauce, Lemon Juice, Lime Juice, Orange Juice, Coffee, Tea, Wine, Beer, Spirits, Vodka, Whiskey, Rum, Gin, Tequila, Brandy, Cognac, Champagne, Sake, Soju, Baijiu, Mead, Cider, Kombucha, Vinegar, Balsamic, Apple Cider Vinegar, Rice Vinegar, White Vinegar, Distilled Vinegar, Malt Vinegar, Wine Vinegar, Sherry Vinegar, Champagne Vinegar, Red Wine Vinegar, White Wine Vinegar, Canola Oil, Sunflower Oil, Safflower Oil, Peanut Oil, Sesame Oil, Coconut Oil, Palm Oil, Avocado Oil, Grapeseed Oil, Walnut Oil, Hazelnut Oil, Almond Oil, Macadamia Oil, Flaxseed Oil, Hemp Oil, Pumpkin Seed Oil, Chili Oil, Garlic Oil, Truffle Oil, Infused Oil, Cooking Spray, Shortening, Lard, Tallow, Ghee, Clarified Butter, Margarine, Cream Cheese, Sour Cream, Yogurt, Buttermilk, Evaporated Milk, Condensed Milk, Powdered Milk, Whey, Casein, Lactose, Glucose, Fructose, Sucrose, Maltose, Dextrose, High Fructose Corn Syrup, Agave, Stevia, Aspartame, Sucralose, Saccharin, Monk Fruit, Erythritol, Xylitol, Sorbitol, Mannitol, Maltitol, Isomalt, Lactitol, Hydrogenated Starch Hydrolysate, Polydextrose, Inulin, Oligofructose, Resistant Dextrin, Soluble Corn Fiber, Psyllium, Methylcellulose, Carboxymethylcellulose, Guar Gum, Xanthan Gum, Locust Bean Gum, Gum Arabic, Gum Tragacanth, Karaya Gum, Gellan Gum, Carrageenan, Agar, Pectin, Gelatin, Collagen, Casein, Whey Protein, Soy Protein, Pea Protein, Rice Protein, Hemp Protein, Egg White Protein, Milk Protein, Beef Protein, Chicken Protein, Fish Protein, Insect Protein, Algae Protein, Mycoprotein, Quorn, Tempeh, Tofu, Seitan, Natto, Miso, Soy Sauce, Tamari, Coconut Aminos, Liquid Aminos, Bragg, Nama Shoyu, Ponzu, Teriyaki, Hoisin, Oyster Sauce, Fish Sauce, Worcestershire, Maggi, Marmite, Vegemite, Bovril, Promite, Cenovis, Mightymite, AussieMite, OzEmite, AussieMite

# Name a programming concept or CS term
Algorithm, Variable, Function, Loop, Array, Object, Class, Pointer, Recursion, Compiler, Interpreter, Database, API, HTTP, TCP, UDP, IP, DNS, HTML, CSS, JavaScript, Python, Java, C, SQL, Git, Linux, Unix, Windows, macOS, Android, iOS, Cloud, Server, Client, Frontend, Backend, Full Stack, DevOps, Agile, Scrum, Kanban, Waterfall, CI, CD, Docker, Kubernetes, AWS, Azure, GCP, REST, GraphQL, JSON, XML, YAML, CSV, Regex, Hash, Encryption, Decryption, Authentication, Authorization, OAuth, JWT, Cookie, Session, Cache, CDN, Load Balancer, Proxy, Firewall, VPN, SSH, SSL, TLS, HTTPS, FTP, SMTP, IMAP, POP3, WebSocket, gRPC, SOAP, RPC, Microservice, Monolith, Serverless, Lambda, Container, Virtual Machine, Hypervisor, Kernel, Process, Thread, Mutex, Semaphore, Deadlock, Race Condition, Garbage Collection, Memory Leak, Stack Overflow, Heap, Stack, Queue, Linked List, Tree, Graph, Hash Table, Binary Search, Quicksort, Mergesort, Heapsort, Bubble Sort, Insertion Sort, Selection Sort, Dijkstra, A Star, BFS, DFS, Dynamic Programming, Greedy Algorithm, Divide and Conquer, Backtracking, Branch and Bound, NP Complete, NP Hard, P vs NP, Turing Machine, Lambda Calculus, Finite Automaton, Regular Expression, Context Free Grammar, Chomsky Hierarchy, Halting Problem, Godel Incompleteness, Church Turing Thesis, Big O, Time Complexity, Space Complexity, Amortized Analysis, Worst Case, Average Case, Best Case, Cache Locality, Branch Prediction, Pipeline, Superscalar, Out of Order, SIMD, MIMD, GPU, TPU, FPGA, ASIC, CPU, RAM, ROM, SSD, HDD, NVMe, SATA, PCIe, USB, Thunderbolt, HDMI, DisplayPort, Ethernet, Wi Fi, Bluetooth, NFC, RFID, GPS, LTE, 5G, 4G, 3G, 2G, GSM, CDMA, UMTS, HSPA, WiMAX, LoRa, Zigbee, Z Wave, Thread, Matter, MQTT, CoAP, AMQP, STOMP, XMPP, IRC, NNTP, Telnet, Rlogin, Rsh, RCP, SCP, SFTP, FTPS, TFTP, NFS, SMB, CIFS, AFP, WebDAV, CalDAV, CardDAV, LDAP, Active Directory, Kerberos, RADIUS, TACACS, Diameter, SNMP, Syslog, NTP, PTP, DHCP, BOOTP, ARP, RARP, ICMP, IGMP, OSPF, BGP, RIP, EIGRP, IS IS, MPLS, VLAN, VXLAN, GRE, IPsec, OpenVPN, WireGuard, SSTP, L2TP, PPTP, SOCKS, HTTP Proxy, Reverse Proxy, Forward Proxy, Transparent Proxy, Anonymizing Proxy, Tor, I2P, Freenet, ZeroNet, IPFS, BitTorrent, Magnet Link, DHT, Tracker, Seed, Peer, Swarm, Piece, Block, Infohash, Announce, Scrape, PEX, LSD, uTP, LEDBAT, BEP, Bencode, Torrent File

# Name a social app or website
Google, YouTube, Facebook, Instagram, Twitter, X, TikTok, Snapchat, LinkedIn, Reddit, Pinterest, WhatsApp, Telegram, Discord, Twitch, Tumblr, Threads, Bluesky, Mastodon, WeChat, Weibo, Line, VK, Signal, BeReal, Clubhouse, Flickr, Vimeo, Quora, Medium, Nextdoor, Truth Social, Gab, Parler, OnlyFans, Patreon, Substack, Wikipedia, Amazon, eBay, Etsy, Craigslist, Airbnb, Uber, Lyft, DoorDash, Uber Eats, Grubhub, Instacart, Netflix, Hulu, Disney Plus, Max, Paramount Plus, Peacock, Apple TV, Prime Video, Spotify, Apple Music, SoundCloud, Bandcamp, Tidal, Deezer, Pandora, iHeartRadio, Audible, Kindle, Goodreads, IMDb, Rotten Tomatoes, Letterboxd, Metacritic, Steam, Epic Games, Xbox, PlayStation, Nintendo, Roblox, Minecraft, Fortnite, Twitch, Kick, YouTube Gaming, Facebook Gaming, Trovo, DLive, Caffeine, Mixer, Hitbox, Azubu, Smashcast, Beam, Mobcrush, Omlet, Periscope, Meerkat, Houseparty, Zoom, Skype, FaceTime, Google Meet, Microsoft Teams, Slack, Webex, GoToMeeting, BlueJeans, Jitsi, Whereby, Around, Gather, Spatial, Horizon Worlds, VRChat, Rec Room, AltspaceVR, Second Life, IMVU, Habbo, Club Penguin, Neopets, Gaia Online, MapleStory, Runescape, World of Warcraft, Final Fantasy XIV, Elder Scrolls Online, Guild Wars 2, Black Desert, Lost Ark, New World, Albion Online, EVE Online, Star Citizen, No Man's Sky, Destiny 2, Warframe, Path of Exile, Diablo, Last Epoch, Grim Dawn, Torchlight, Titan Quest, Sacred, Divine Divinity, Baldur's Gate, Icewind Dale, Planescape Torment, Neverwinter Nights, Dragon Age, Mass Effect, Knights of the Old Republic, Jade Empire, The Witcher, Cyberpunk 2077, Skyrim, Oblivion, Morrowind, Daggerfall, Arena, Fallout, Fallout 2, Fallout 3, Fallout New Vegas, Fallout 4, Fallout 76, Starfield, Outer Worlds, Avowed, Pillars of Eternity, Tyranny, Pentiment, Grounded, Outer Worlds 2, Avowed, Fable, Perfect Dark, Banjo Kazooie, Conker, Viva Pinata, Kameo, Grabbed by the Ghoulies, Project Gotham, Forza, Halo, Gears of War, Crackdown, State of Decay, Sunset Overdrive, Quantum Break, Alan Wake, Control, Max Payne, Death Rally, Trials, Ori, Cuphead is not Xbox exclusive wait

# Name a car model
Mustang, Camaro, Corvette, Model T, Model S, Model 3, Model X, Model Y, Civic, Accord, Corolla, Camry, Prius, RAV4, CR V, Pilot, Odyssey, Sienna, Highlander, 4Runner, Tacoma, Tundra, F 150, Silverado, Ram 1500, Wrangler, Cherokee, Grand Cherokee, Explorer, Escape, Bronco, Ranger, Maverick, Lightning, Cybertruck, Rivian R1T, Rivian R1S, Lucid Air, Polestar 2, Ioniq 5, Ioniq 6, EV6, EV9, Mach E, ID 4, ID Buzz, Leaf, Bolt, Volt, Spark, Sonic, Cruze, Malibu, Impala, Tahoe, Suburban, Yukon, Escalade, Navigator, Expedition, Sequoia, Land Cruiser, Patrol, Defender, Discovery, Range Rover, Evoque, Velar, Bentayga, Urus, Cullinan, Ghost, Phantom, Dawn, Wraith, Spectre, Continental GT, Flying Spur, Bentayga, DB11, DB12, Vantage, DBS, Valhalla, Valour, 911, Cayman, Boxster, Panamera, Macan, Cayenne, Taycan, 718, Carrera, Turbo, GT3, GT2, 918, Carrera GT, 959, 356, 550, 904, 906, 907, 908, 909, 910, 911, 912, 914, 924, 928, 944, 968, 356 Speedster, 550 Spyder, F40, F50, Enzo, LaFerrari, SF90, 296, Roma, Portofino, 812, Purosangue, GTC4Lusso, California, 488, 458, 430, 360, 355, 348, 328, 308, 288, 250, 275, 330, 365, 512, Testarossa, Daytona, Dino, Mondial, 348, 355, 360, 430, 458, 488, F8, SF90, 296 GTB, Roma, Portofino M, 812 Superfast, Purosangue, Aventador, Huracan, Revuelto, Urus, Countach, Diablo, Murcielago, Gallardo, Miura, Espada, Jalpa, Urraco, Silhouette, Jarama, Islero, 400GT, 350GT, LM002, Sesto Elemento, Veneno, Centenario, Sian, Countach LPI 800 4, Revuelto, Temerario, Fenomeno, Chiron, Veyron, Divo, Centodieci, Bolide, Mistral, Tourbillon, EB110, Type 35, Type 41 Royale, Type 57, Atlantic, Atalante, Ventoux, Galibier, 16C Galibier, Veyron, Chiron, Divo, Centodieci, Bolide, Mistral, Tourbillon, P1, Senna, Speedtail, Elva, Artura, 750S, 720S, 650S, 570S, 540C, 600LT, 675LT, 765LT, GT, 12C, MP4 12C, F1, SLR, SLR McLaren, Mercedes SLR, CLK GTR, CLK LM, 300 SL, 190 SL, 280 SL, 350 SL, 450 SL, 560 SL, SL 500, SL 55, SL 63, SL 65, SLS AMG, AMG GT, GT R, GT Black Series, One, Project One, AMG One, CLK, CLK 55, CLK 63, C 63, E 63, S 63, G 63, G Wagon, G Class, Unimog, Sprinter, Vito, V Class, Metris, Citan, EQS, EQE, EQC, EQA, EQB, EQV, EQS SUV, Maybach, S Class, E Class, C Class, A Class, B Class, CLA, CLS, CLE, GLC, GLE, GLS, GLA, GLB, GLK, ML, GL, R Class, SLK, SLC, SL, CLK, CL, SLR, SLS, AMG GT, One
'''


def add_curated(bank):
    block = None
    answers = []
    def flush():
        if block:
            items = []
            for part in answers:
                names = [n.strip() for n in part.split("=") if n.strip()]
                if names:
                    items.append(names[0])
                    # keep aliases by joining later; spread uses unique names only
            # Re-parse with aliases preserved
            raw_items = []
            for part in ",".join(answers).split(","):
                names = [n.strip() for n in part.split("=") if n.strip()]
                if names:
                    raw_items.append("=".join(names) if len(names) > 1 else names[0])
            # For curated, pass primary names; aliases added after if present
            primaries = []
            for part in ",".join(answers).split(","):
                names = [clean(n) or titleish(n) for n in part.split("=")]
                names = [n for n in names if n]
                if names:
                    primaries.append(names[0])
            bank.add(block, primaries, priority=100, min_n=8, cap=48, keep_order=True)
    for raw in CURATED.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("# "):
            flush()
            block = line[2:].strip()
            answers = []
        elif block:
            answers.append(line)
    flush()


def add_datasets(bank):
    birds = load_json("animals/birds_north_america.json")["birds"]
    all_birds = [m for fam in birds for m in fam["members"]]
    bank.add("Name a North American bird", all_birds, 90, cap=48)
    for fam in birds:
        name = fam["family"].replace(",", " and")
        bank.add(f"Name a North American {name.lower()} bird", fam["members"], 72, min_n=8)

    bank.add("Name a cat breed", load_json("animals/cats.json")["cats"], 92)
    bank.add("Name a common animal", load_json("animals/common.json")["animals"], 92)
    dinos = [d for d in load_json("animals/dinosaurs.json")["dinosaurs"] if " " not in d and d[0].isupper() and not d.endswith("ia") or True]
    dinos = [d for d in load_json("animals/dinosaurs.json")["dinosaurs"] if re.fullmatch(r"[A-Z][a-z]+", d)]
    bank.add("Name a dinosaur genus", dinos, 88, cap=48)
    bank.add("Name a horse breed", load_json("animals/horses.json")["horses"], 86)
    bank.add("Name a rabbit breed", load_json("animals/rabbits.json")["rabbits"], 80)
    bank.add("Name a room in a house or building", load_json("architecture/rooms.json")["rooms"], 88)
    bank.add("Name an art movement", load_json("art/isms.json")["isms"], 86)
    bank.add("Name an academic subject", load_json("books/academic_subjects.json")["subjects"], 80)
    bank.add("Name a Crayola crayon color", [c["color"] for c in load_json("colors/crayola.json")["colors"]], 84)
    bank.add("Name a newspaper", load_json("corporations/newspapers.json")["newspapers"], 82)
    bank.add("Name a Fortune 500 company", load_json("corporations/fortune500.json")["companies"], 84)

    movies = load_json("film-tv/popular-movies.json")["popular-movies"]
    bank.add("Name a classic or award winning movie", movies, 90)
    decades = defaultdict(list)
    for m in movies:
        y = re.search(r"\((\d{4})\)", m)
        title = re.sub(r"\s*\(\d{4}\)\s*$", "", m)
        if y:
            decades[int(y.group(1)) // 10 * 10].append(title)
    for dec, titles in sorted(decades.items()):
        bank.add(f"Name a well known movie from the {dec}s", titles, 78, min_n=8)

    bank.add("Name a TV show", load_json("film-tv/tv_shows.json")["tv_shows"], 90, cap=48)
    bank.add("Name a Game of Thrones house", load_json("film-tv/game-of-thrones-houses.json").get("royal_houses") or load_json("film-tv/game-of-thrones-houses.json").get("houses") or [], 80, min_n=6)

    beers = load_json("foods/beer_styles.json")
    beer_names = beers.get("beer_styles") or beers.get("beers") or []
    bank.add("Name a beer style", beer_names, 84)
    pastries = load_json("foods/breads_and_pastries.json")
    bank.add("Name a pastry", pastries.get("pastries") or [], 86)
    bank.add("Name a condiment", load_json("foods/condiments.json")["condiments"], 86)
    bank.add("Name a fish or seafood", load_json("foods/fish.json")["fish"], 88)
    bank.add("Name a hot pepper", [p for v in load_json("foods/hot_peppers.json").values() if isinstance(v, list) for p in v], 84)
    bank.add("Name a sausage", load_json("foods/sausages.json")["sausages"], 80, cap=48)

    poke = load_json("games/pokemon.json")["pokemon"]
    poke_names = [p["name"] for p in poke]
    bank.add("Name a Pokemon", poke_names, 94, cap=48)
    by_type = defaultdict(list)
    for p in poke:
        t = POKE_TYPES.get(int(p.get("type1_id") or 0))
        if t:
            by_type[t].append(p["name"])
    for t, names in by_type.items():
        bank.add(f"Name a {t} type Pokemon", names, 76)
    gens = defaultdict(list)
    for p in poke:
        gens[int(p.get("generation_id") or 0)].append(p["name"])
    for g, names in sorted(gens.items()):
        if g:
            bank.add(f"Name a generation {g} Pokemon", names, 74)

    bank.add("Name a professional wrestling move", load_json("games/wrestling_moves.json").get("moves") or [], 70, cap=40)
    bank.add("Name a Canadian city", [m["name"] for m in load_json("geography/canadian_municipalities.json")["municipalities"]], 88)
    bank.add("Name an English city", load_json("geography/english_towns_cities.json")["cities"], 86)
    bank.add("Name an English town", load_json("geography/english_towns_cities.json")["towns"], 78, cap=48)
    prefs = []
    for region in load_json("geography/japanese_prefectures.json")["regions"]:
        prefs.extend(region["prefectures"])
        bank.add(f"Name a prefecture in {region['region']}", region["prefectures"], 70, min_n=6)
    bank.add("Name a Japanese prefecture", prefs, 86)
    bank.add("Name a nationality", load_json("geography/nationalities.json")["nationalities"], 90, cap=48)
    bank.add("Name a river", [r["name"] for r in load_json("geography/rivers.json")["rivers"]], 90)
    bank.add("Name a US state capital", [c["capital"] for c in load_json("geography/us_state_capitals.json")["capitals"]], 92)
    bank.add("Name a local or regional wind", load_json("geography/winds.json")["winds"], 74)

    bank.add("Name an author", load_json("humans/authors.json")["authors"], 80, cap=48)
    actors = load_json("humans/britishActors.json")
    actor_names = actors.get("britishActors") or actors.get("actors") or []
    bank.add("Name a British actor", actor_names, 82, cap=48, keep_order=True)
    celebs = [n for n in load_json("humans/celebrities.json")["celebrities"] if celebrity_ok(n)]
    bank.add("Name a celebrity", celebs, 88, cap=48)
    occ = [o for o in load_json("humans/occupations.json")["occupations"] if not STOP_OCC.search(o) and len(o.split()) <= 3]
    bank.add("Name a job or occupation", occ, 90, cap=48)
    scientists = [
        "Albert Einstein", "Isaac Newton", "Marie Curie", "Charles Darwin", "Galileo",
        "Stephen Hawking", "Nikola Tesla", "Louis Pasteur", "Ada Lovelace", "Alan Turing",
    ] + load_json("humans/scientists.json")["scientists"]
    bank.add("Name a scientist", scientists, 88, cap=48, keep_order=True)
    tolkien = load_json("humans/tolkienCharacterNames.json")
    bank.add("Name a Tolkien character", tolkien.get("names") or tolkien.get("tolkienCharacterNames") or [], 84, cap=48)
    bank.add("Name a WWE wrestler", load_json("humans/wrestlers.json")["wrestlers"], 82)

    bank.add("Name a fabric", load_json("materials/fabrics.json")["fabrics"], 80, cap=48)
    bank.add("Name a gemstone species", load_json("materials/gemstones.json")["gemstones"], 80, cap=48)
    bank.add("Name a metal", load_json("materials/layperson-metals.json").get("layperson metals") or [], 78, min_n=8)
    genres = load_json("music/genres.json")
    genre_names = genres.get("genres") or genres.get("music_genres") or []
    if isinstance(genre_names, dict):
        genre_names = list(genre_names)
    bank.add("Name a music genre or subgenre", genre_names, 84, cap=48)
    bank.add("Name a Rock and Roll Hall of Fame artist", [a["name"] for a in load_json("music/rock_hall_of_fame.json")["artists"]], 86)
    bank.add("Name a Greek titan", load_json("mythology/greek_titans.json")["greek_titans"], 82)
    bank.add("Name a mythological monster", load_json("mythology/monsters.json")["names"], 88)
    bank.add("Name a Roman god or goddess", load_json("mythology/roman_deities.json")["roman_deities"], 86)
    bank.add("Name a clothing item", load_json("objects/clothing.json")["clothes"], 88)
    objs = [o for o in load_json("objects/objects.json")["objects"] if "bag of" not in o and len(o.split()) <= 3]
    bank.add("Name a household object", objs, 80, cap=48)
    bank.add("Name a plant", [p["name"] for p in load_json("plants/plants.json")["plants"]], 86, cap=48)
    sports = [s for s in load_json("sports/sports.json")["sports"] if len(s) > 2 and not s[0].isdigit()]
    bank.add("Name a sport or sporting event", sports, 84, cap=48)
    bank.add("Name a La Liga club", [t["name"] for t in load_json("sports/football/laliga_teams.json")["laLiga_teams"]], 84)
    bank.add("Name a Serie A club", [t["name"] for t in load_json("sports/football/serieA.json")["serieA_teams"]], 84)
    oly = load_json("sports/olympics.json")["olympics"]
    bank.add("Name a Summer Olympics host city", [g["city"] for g in oly["summer"]], 86)
    bank.add("Name a Winter Olympics host city", [g["city"] for g in oly.get("winter") or []], 82)
    bank.add("Name a home appliance", load_json("technology/appliances.json")["appliances"], 86)
    bank.add("Name a knot", load_json("technology/knots.json").get("knots") or [], 72, cap=40)

    # Letter prompts from large mixed lists.
    add_letters(bank, "a Pokemon", poke_names, 50)
    add_letters(bank, "a North American bird", all_birds, 48)
    add_letters(bank, "a plant", [p["name"] for p in load_json("plants/plants.json")["plants"]], 46)
    add_letters(bank, "a nationality", load_json("geography/nationalities.json")["nationalities"], 52)
    add_letters(bank, "a river", [r["name"] for r in load_json("geography/rivers.json")["rivers"]], 48)
    add_letters(bank, "a TV show", load_json("film-tv/tv_shows.json")["tv_shows"], 46)
    add_letters(bank, "a celebrity", celebs, 46)
    add_letters(bank, "a scientist", load_json("humans/scientists.json")["scientists"], 46)
    add_letters(bank, "a job", occ, 48)
    add_letters(bank, "a sport", sports, 46)
    add_letters(bank, "an English town", load_json("geography/english_towns_cities.json")["towns"], 44)
    add_letters(bank, "a Fortune 500 company", load_json("corporations/fortune500.json")["companies"], 46)
    add_letters(bank, "a cat breed", load_json("animals/cats.json")["cats"], 48)
    add_letters(bank, "a horse breed", load_json("animals/horses.json")["horses"], 44)
    add_letters(bank, "a Crayola color", [c["color"] for c in load_json("colors/crayola.json")["colors"]], 44)
    add_letters(bank, "a dinosaur", dinos, 42)
    add_letters(bank, "a US state capital", [c["capital"] for c in load_json("geography/us_state_capitals.json")["capitals"]], 50)
    add_letters(bank, "a country", load_json("geography/countries.json")["countries"], 54)
    add_letters(bank, "a gemstone", load_json("materials/gemstones.json")["gemstones"], 42)
    add_letters(bank, "a fabric", load_json("materials/fabrics.json")["fabrics"], 40)
    add_letters(bank, "a sausage", load_json("foods/sausages.json")["sausages"], 38)
    add_letters(bank, "a condiment", load_json("foods/condiments.json")["condiments"], 42)
    add_letters(bank, "a fish or seafood", load_json("foods/fish.json")["fish"], 44)
    add_letters(bank, "a household object", objs, 40)
    add_letters(bank, "a clothing item", load_json("objects/clothing.json")["clothes"], 44)
    add_letters(bank, "an appliance", load_json("technology/appliances.json")["appliances"], 42)
    add_letters(bank, "a music genre", genre_names if isinstance(genre_names, list) else [], 42)
    add_letters(bank, "a British actor", actor_names, 42)
    add_letters(bank, "an author surname", load_json("humans/authors.json")["authors"], 40)
    add_letters(bank, "a newspaper", load_json("corporations/newspapers.json")["newspapers"], 42)
    add_letters(bank, "a Canadian city", [m["name"] for m in load_json("geography/canadian_municipalities.json")["municipalities"]], 46)
    add_letters(bank, "a mythological monster", load_json("mythology/monsters.json")["names"], 44)
    add_letters(bank, "a Tolkien character", tolkien.get("names") or [], 40)
    add_letters(bank, "a WWE wrestler", load_json("humans/wrestlers.json")["wrestlers"], 40)
    add_letters(bank, "a Rock Hall artist", [a["name"] for a in load_json("music/rock_hall_of_fame.json")["artists"]], 42)
    add_letters(bank, "an academic subject", load_json("books/academic_subjects.json")["subjects"], 40)
    add_letters(bank, "an art movement", load_json("art/isms.json")["isms"], 40)
    add_letters(bank, "a room", load_json("architecture/rooms.json")["rooms"], 42)
    add_letters(bank, "a common animal", load_json("animals/common.json")["animals"], 46)

    bank.add("Name an apple cultivar", load_json("foods/apple_cultivars.json")["cultivars"], 70, cap=48)
    bank.add("Name a classic restaurant menu item", load_json("foods/menuItems.json")["menuItems"], 76, cap=48)
    wiki = load_json("colors/wikipedia.json")
    wiki_names = [c["name"] if isinstance(c, dict) else c for c in wiki]
    bank.add("Name a named color", wiki_names, 74, cap=48)
    metros = []
    for row in load_json("geography/us_metropolitan_areas.json")["areas"]["metropolitan"]:
        metros.append((row["name"] or "").split(",")[0].strip())
    bank.add("Name a US metropolitan area", metros, 80, cap=48)
    nyc = load_json("geography/nyc_neighborhood_zips.json")["neighborhoods"]
    bank.add("Name a New York City neighborhood", [n.get("neighborhood") or n.get("name") for n in nyc], 72, min_n=8)
    sf = load_json("geography/sf_neighborhoods.json")["neighborhoods"]
    bank.add("Name a San Francisco neighborhood", [n["name"] for n in sf], 70)
    london = load_json("geography/london_underground_stations.json")["stations"]
    bank.add("Name a London Underground station", [s["name"] for s in london], 74, cap=48)
    # The original bank already has a curated board-game prompt.
    bank.add("Name a dog breed from a kennel list", load_json("animals/dogs.json")["dogs"], 80, cap=48)
    add_letters(bank, "an apple cultivar", load_json("foods/apple_cultivars.json")["cultivars"], 36)
    add_letters(bank, "a named color", wiki_names, 36)
    add_letters(bank, "a US metro area", metros, 40)
    add_letters(bank, "a London Underground station", [s["name"] for s in london], 38)
    add_letters(bank, "a dog breed", load_json("animals/dogs.json")["dogs"], 42)
    add_letters(bank, "a menu item", load_json("foods/menuItems.json")["menuItems"], 38)
    add_letters(bank, "a San Francisco neighborhood", [n["name"] for n in sf], 34)


def add_geography(bank):
    rows = list(csv.DictReader((CACHE / "world-cities.csv").open()))
    by_country = defaultdict(list)
    by_state = defaultdict(list)
    all_cities = []
    us_cities = []
    for r in rows:
        name = clean(r.get("name") or "")
        if not name or not city_ok(name):
            continue
        country = (r.get("country") or "").strip()
        sub = (r.get("subcountry") or "").strip()
        by_country[country].append(name)
        all_cities.append(name)
        if country == "United States" and sub:
            by_state[sub].append(name)
            us_cities.append(name)

    bank.add("Name a city in the world", all_cities, 80, cap=48)
    bank.add("Name a US city", us_cities, 88, cap=48)
    add_letters(bank, "a world city", all_cities, 36, min_n=12)
    add_letters(bank, "a US city", us_cities, 42, min_n=10)

    for state, cities in sorted(by_state.items()):
        if state in {"District of Columbia", "Puerto Rico"}:
            continue
        present = {squash(x) for x in cities}
        head = [c for c in US_CITY_SEEDS.get(state, []) if squash(c) in present]
        ordered = head + [c for c in cities if squash(c) not in {squash(x) for x in head}]
        bank.add(f"Name a city in {state}", ordered, 70, min_n=6, cap=36, keep_order=bool(head))

    pretty = {
        "United States": "the United States",
        "United Kingdom": "the United Kingdom",
        "Korea, Republic of": "South Korea",
        "Korea, Democratic People's Republic of": "North Korea",
        "Russian Federation": "Russia",
        "Viet Nam": "Vietnam",
        "Iran, Islamic Republic of": "Iran",
        "Syrian Arab Republic": "Syria",
        "Tanzania, United Republic of": "Tanzania",
        "Venezuela, Bolivarian Republic of": "Venezuela",
        "Bolivia, Plurinational State of": "Bolivia",
        "Moldova, Republic of": "Moldova",
        "Macedonia, the former Yugoslav Republic of": "North Macedonia",
        "Congo, Democratic Republic of the": "DR Congo",
        "Congo": "the Republic of the Congo",
        "Micronesia, Federated States of": "Micronesia",
        "Palestine, State of": "Palestine",
        "Taiwan, Province of China": "Taiwan",
        "Hong Kong": "Hong Kong",
        "Macao": "Macao",
        "Côte d'Ivoire": "Ivory Coast",
        "Türkiye": "Turkey",
        "Czechia": "Czechia",
        "Lao People's Democratic Republic": "Laos",
        "Brunei Darussalam": "Brunei",
        "Cabo Verde": "Cape Verde",
        "Swaziland": "Eswatini",
        "Myanmar": "Myanmar",
    }
    countries = sorted(by_country, key=lambda c: -zipf(pretty.get(c, c)))
    for country in countries:
        cities = by_country[country]
        if len(unique(cities)) < 8:
            continue
        if country in {"United States"}:
            continue
        label = pretty.get(country, country)
        pri = 68 if zipf(label) >= 3.4 else 55
        present = {squash(x) for x in cities}
        head = [c for c in WORLD_CITY_SEEDS.get(label, WORLD_CITY_SEEDS.get(country, [])) if squash(c) in present]
        ordered = head + [c for c in cities if squash(c) not in {squash(x) for x in head}]
        bank.add(f"Name a city in {label}", ordered, pri, min_n=8, cap=36, keep_order=bool(head))


def write_famous():
    names = []
    seen = set()

    def add_name(n):
        n = clean(n) or titleish(n)
        if not n:
            return
        key = squash(n)
        if key and key not in seen:
            seen.add(key)
            names.append(n)

    block = None
    taken = 0
    for raw in CURATED.splitlines():
        line = raw.strip()
        if line.startswith("# "):
            block = line
            taken = 0
            continue
        if not block or taken >= 3:
            continue
        for part in line.split(","):
            primary = part.split("=")[0].strip()
            add_name(primary)
            taken += 1
            if taken >= 3:
                break
    extras = [
        "Pikachu", "Charizard", "Mario", "Link", "Mickey Mouse", "Harry Potter", "Hermione Granger",
        "Luke Skywalker", "Darth Vader", "Batman", "Superman", "Spider-Man", "SpongeBob",
        "New York", "Los Angeles", "Chicago", "London", "Paris", "Tokyo", "Rome", "Berlin",
        "Snickers", "Coca-Cola", "Pepsi", "McDonald's", "Starbucks", "Nike", "Apple", "Google",
        "Harvard", "Yale", "Oxford", "Cambridge", "MIT", "Stanford",
        "Taylor Swift", "Beyonce", "Madonna", "Michael Jackson", "Prince", "Whitney Houston",
        "George Clooney", "Brad Pitt", "Angelina Jolie", "Oprah Winfrey", "Tom Cruise", "Tom Hanks",
        "Leonardo DiCaprio", "Jennifer Lawrence", "Scarlett Johansson", "Denzel Washington",
        "Meryl Streep", "Morgan Freeman", "Robert Downey Jr.", "Chris Hemsworth", "Emma Watson",
        "Daniel Radcliffe", "Hugh Grant", "Emma Thompson", "Patrick Stewart", "Ian McKellen",
        "Keira Knightley", "Benedict Cumberbatch", "Julie Andrews", "Maggie Smith", "Sean Connery",
        "Adele", "Ed Sheeran", "Rihanna", "Drake", "Kanye West", "Jay Z", "Lady Gaga", "Bruno Mars",
        "Justin Bieber", "Eminem", "Katy Perry", "Shakira", "Elton John", "Paul McCartney",
        "Barack Obama", "Donald Trump", "LeBron James", "Michael Jordan", "Serena Williams",
        "Lionel Messi", "Cristiano Ronaldo", "Tom Brady", "Usain Bolt", "Simone Biles",
        "Albert Einstein", "Isaac Newton", "Marie Curie", "Charles Darwin", "Stephen Hawking",
        "William Shakespeare", "Jane Austen", "Charles Dickens", "Mark Twain", "J.K. Rowling",
        "Bach", "Mozart", "Beethoven", "Handel", "Chopin", "Tchaikovsky",
    ]
    for n in extras:
        add_name(n)
    FAMOUS_OUT.write_text("# Famous answers boosted during rarity scoring.\n" + "\n".join(names) + "\n")
    seeds = {}
    for state, cities in US_CITY_SEEDS.items():
        seeds[f"Name a city in {state}"] = cities
    for country, cities in WORLD_CITY_SEEDS.items():
        seeds[f"Name a city in {country}"] = cities
        seeds[f"Name a city in the {country}"] = cities
    CITY_SEEDS_OUT.write_text(json.dumps(seeds, indent=2, ensure_ascii=True) + "\n")
    _bank.FAMOUS = _bank.load_famous()
    _bank.CITY_SEEDS = _bank.load_city_seeds()
    print(f"wrote {len(names)} famous names to {FAMOUS_OUT}")
    print(f"wrote {len(seeds)} city seed lists to {CITY_SEEDS_OUT}")


def write_out(bank):
    # Keep the highest-priority 1050 prompts.
    ranked = sorted(bank.items, key=lambda x: (-x[0], x[1].lower()))
    chosen = ranked[:TARGET]
    if len(chosen) < TARGET:
        raise SystemExit(f"only generated {len(chosen)} prompts, need {TARGET}")
    lines = ["// Extra prompts for the expanded bank. Tiers are assigned by tools/build_bank.py."]
    for _, prompt, answers in sorted(chosen, key=lambda x: x[1].lower()):
        lines.append("# " + prompt)
        lines.append(", ".join(answers))
    OUT.write_text("\n".join(lines) + "\n")
    ordered = {prompt: answers for _, prompt, answers in chosen if prompt in bank.ordered}
    ORDER_SEEDS_OUT.write_text(json.dumps(ordered, indent=2, ensure_ascii=True) + "\n")
    print(f"wrote {len(chosen)} prompts to {OUT} from {len(bank.items)} candidates")
    print(f"wrote {len(ordered)} ordered prompts to {ORDER_SEEDS_OUT}")


def main():
    ensure_data()
    write_famous()
    bank = Bank()
    add_curated(bank)
    add_datasets(bank)
    add_geography(bank)
    write_out(bank)


if __name__ == "__main__":
    main()
