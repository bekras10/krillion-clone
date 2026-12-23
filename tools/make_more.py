#!/usr/bin/env python3
"""Write data/more.txt: extra prompts with unscoped answer lists."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
countries = json.loads(Path("/tmp/countries.json").read_text())
un = [c for c in countries if c.get("unMember")]

def names_of(c):
    common = c["name"]["common"]
    alts = []
    for a in c.get("altSpellings") or []:
        if a and a != common and len(a) > 2 and "," not in a and a.isascii():
            alts.append(a)
    # Keep a couple of short official aliases, not every spelling.
    return "=".join([common] + alts[:2])

def line(items):
    return ", ".join(items)

blocks = []

def add(prompt, items):
    items = [i for i in items if i and "," not in i.split("=")[0]]
    if len(items) >= 6:
        blocks.append("# " + prompt + "\n" + line(items))

add("Name a UN member country", [names_of(c) for c in un])
add("Name a capital of a UN member country", [c["capital"][0] for c in un if c.get("capital")])

for region in ["Africa", "Asia", "Europe", "Oceania"]:
    group = [c for c in un if c.get("region") == region]
    add(f"Name a capital city in {region}", [c["capital"][0] for c in group if c.get("capital")])

americas = [c for c in un if c.get("region") == "Americas"]
add("Name a country in the Americas", [names_of(c) for c in americas])
add("Name a capital city in the Americas", [c["capital"][0] for c in americas if c.get("capital")])

from collections import defaultdict
subs = defaultdict(list)
for c in un:
    if c.get("subregion"):
        subs[c["subregion"]].append(c)
for sub, group in sorted(subs.items()):
    if len(group) >= 8:
        add(f"Name a country in {sub}", [names_of(c) for c in group])
        add(f"Name a capital city in {sub}", [c["capital"][0] for c in group if c.get("capital")])

add("Name a landlocked country", [names_of(c) for c in un if c.get("landlocked")])
add("Name a country with no land border", [names_of(c) for c in un if not c.get("borders")])

by_code = {c["cca3"]: c for c in countries}
for c in un:
    borders = [by_code[b]["name"]["common"] for b in c.get("borders") or [] if b in by_code and by_code[b].get("unMember")]
    if len(borders) >= 6:
        add(f"Name a country that borders {c['name']['common']}", borders)

currencies = sorted({v["name"] for c in un for v in (c.get("currencies") or {}).values() if v.get("name") and "," not in v["name"]})
add("Name a currency of a UN member country", currencies)

langs = sorted({lang for c in un for lang in (c.get("languages") or {}).values() if lang and "," not in lang})
add("Name an official language of a UN member country", langs)

# Extra category lists. Aliases use =. No tier letters.
EXTRA = r'''
# Name a noodle dish
Ramen, Pho, Pad Thai, Udon, Soba, Lo Mein, Chow Mein, Laksa, Khao Soi, Dan Dan Noodles=Dan Dan, Zaru Soba, Yakisoba, Japchae, Pancit, Mie Goreng, Hokkien Mee, Beef Noodle Soup, Wonton Noodle Soup, Singapore Noodles, Rice Noodles, Glass Noodles, Somen, Hiya Chu, Naengmyeon, Jajangmyeon, Bibim Guksu, Bun Bo Hue, Mi Quang, Cao Lau, Bak Chor Mee, Char Kway Teow, Hokkien Prawn Mee, Laksa Lemak, Assam Laksa, Mohinga, Khao Poon, Khanom Chin, Thukpa, Chow Fun, Beef Chow Fun, Yi Mein, Longevity Noodles, Zhajiangmian, Biang Biang Noodles, Dao Xiao Mian, Youpo Mian, Re Gan Mian, Hot Dry Noodles, Liangpi, Ants Climbing a Tree, Ma Yi Shang Shu, Spaghetti, Fettuccine Alfredo, Cacio e Pepe, Carbonara, Bolognese, Pesto Pasta, Mac and Cheese, Lasagna

# Name a variety of wine
Cabernet Sauvignon=Cabernet, Merlot, Pinot Noir, Chardonnay, Sauvignon Blanc, Riesling, Syrah=Shiraz, Malbec, Zinfandel, Pinot Grigio=Pinot Gris, Moscato, Prosecco, Champagne, Rose, Grenache, Tempranillo, Sangiovese, Nebbiolo, Barbera, Gamay, Viognier, Gewurztraminer, Chenin Blanc, Semillon, Albarino, Verdejo, Gruner Veltliner, Carmenere, Petite Sirah, Mourvedre, Pinot Blanc, Torrontes, Assyrtiko, Vermentino, Cortese, Garganega, Trebbiano, Nero d'Avola, Aglianico, Montepulciano, Dolcetto, Corvina, Lambrusco, Beaujolais, Bordeaux, Burgundy, Chianti, Rioja, Port, Sherry, Madeira, Marsala, Ice Wine, Orange Wine

# Name a coffee drink
Espresso, Latte, Cappuccino, Americano, Mocha, Macchiato, Flat White, Cold Brew, Iced Coffee, Cortado, Affogato, Red Eye, Black Eye, Lungo, Ristretto, Doppio, Breve, Cafe au Lait, Cafe con Leche, Turkish Coffee, Irish Coffee, Frappe, Nitro Cold Brew, Pour Over, Drip Coffee, French Press, Instant Coffee, Cafe Bombon, Piccolo, Galão, Antoccino, Eiskaffee, Mazagran, Ca Phe Sua Da, Yuanyang, Kopi, Cafe de Olla, Shakerato, Marocchino

# Name a type of tea
Black Tea, Green Tea, Oolong, White Tea, Pu-erh=Pu erh, Earl Grey, English Breakfast, Chai, Matcha, Jasmine Tea, Peppermint Tea, Chamomile, Rooibos, Yerba Mate, Darjeeling, Assam, Ceylon, Sencha, Gyokuro, Hojicha, Genmaicha, Lapsang Souchong, Gunpowder Tea, Dragon Well=Longjing, Tieguanyin, Milk Tea, Bubble Tea, Herbal Tea, Hibiscus Tea, Lemon Ginger Tea, Masala Chai, Moroccan Mint, Keemun, Nilgiri, Kukicha, Bancha, Tencha, Yellow Tea, Dark Tea

# Name a sauce or condiment
Ketchup, Mustard, Mayonnaise=Mayo, Soy Sauce, Hot Sauce, Barbecue Sauce=BBQ Sauce, Ranch, Salsa, Pesto, Hummus, Guacamole, Tzatziki, Hollandaise, Bechamel, Marinara, Alfredo, Teriyaki, Hoisin, Sriracha, Tabasco, Worcestershire, Fish Sauce, Oyster Sauce, Tahini, Chimichurri, Aioli, Relish, Chutney, Gravy, Cranberry Sauce, Tartar Sauce, Cocktail Sauce, Horseradish, Wasabi, Ponzu, Gochujang, Sambal, Harissa, Romesco, Mole, Chimichurri Sauce, Mint Sauce, Apple Sauce, Brown Sauce, HP Sauce, Salad Cream, Thousand Island, Blue Cheese Dressing, Vinaigrette, Caesar Dressing

# Name a breakfast food
Eggs, Bacon, Toast, Pancakes, Waffle, Cereal, Oatmeal=Porridge, Yogurt, Bagel, Croissant, Muffin, Granola, French Toast, Omelette=Omelet, Sausage, Hash Browns, Breakfast Burrito, Avocado Toast, Smoothie, Fruit Salad, English Muffin, Biscuit and Gravy, Grits, Congee, Dim Sum, Full English, Shakshuka, Chilaquiles, Huevos Rancheros, Acai Bowl, Overnight Oats, Breakfast Sandwich, Cinnamon Roll, Danish, Scone, Crumpet, Kedgeree, Kippers, Breakfast Pizza

# Name a dessert
Ice Cream, Cake, Cookie, Brownie, Pie, Cheesecake, Pudding, Chocolate, Donut=Doughnut, Cupcake, Tiramisu, Creme Brulee, Mousse, Sorbet, Gelato, Apple Pie, Banana Split, Sundae, Milkshake, Churro, Baklava, Macaron, Eclair, Cannoli, Pavlova, Trifle, Bread Pudding, Rice Pudding, Flan, Crepe, Waffle, Cobbler, Crumble, Tart, Fudge, Truffle, Marshmallow, Cotton Candy, Frozen Yogurt, Panna Cotta, Profiterole, Madeira Cake, Sticky Toffee Pudding, Banoffee, Key Lime Pie, Pecan Pie, Pumpkin Pie, Black Forest Cake, Red Velvet Cake, Carrot Cake, Tres Leches, Gulab Jamun, Mochi, Dorayaki, Taiyaki

# Name a sandwich
BLT, Grilled Cheese, Club Sandwich, Reuben, Philly Cheesesteak=Cheesesteak, Hamburger=Burger, Hot Dog, Panini, Submarine=Sub, Po Boy, Cubano=Cuban Sandwich, Monte Cristo, Croque Monsieur, Banh Mi, Falafel Wrap, Gyro, Shawarma, Pulled Pork Sandwich, Meatball Sub, Tuna Salad Sandwich, Egg Salad Sandwich, Chicken Salad Sandwich, Caprese Sandwich, French Dip, Patty Melt, Sloppy Joe, Lobster Roll, Muffuletta, Italian Beef, Jibarito, Cemita, Tortas, Katsu Sando, Tea Sandwich, Open Faced Sandwich, Bacon Butty, Chip Butty, Ploughman's

# Name a soup
Tomato Soup, Chicken Noodle Soup, Chicken Soup, Miso Soup, Pho, Ramen, Clam Chowder, French Onion Soup, Minestrone, Gazpacho, Borscht, Lentil Soup, Split Pea Soup, Potato Soup, Broccoli Cheddar Soup, Wonton Soup, Egg Drop Soup, Hot and Sour Soup, Tom Yum, Tom Kha, Laksa, Gumbo, Chili, Bisque, Lobster Bisque, Bouillabaisse, Cioppino, Mulligatawny, Avgolemono, Caldo Verde, Menudo, Pozole, Pho Bo, Bun Rieu, Sinigang, Soto Ayam, Laksa Soup, Scotch Broth, Cock a Leekie, Waterzooi, Ribollita, Zuppa Toscana, Matzo Ball Soup, Cream of Mushroom, Cream of Tomato, Vichyssoise, Corn Chowder, Seafood Chowder

# Name a Major League Baseball team
New York Yankees=Yankees, Los Angeles Dodgers=Dodgers, Boston Red Sox=Red Sox, Chicago Cubs=Cubs, San Francisco Giants, St. Louis Cardinals=Cardinals, Atlanta Braves=Braves, Houston Astros=Astros, New York Mets=Mets, Philadelphia Phillies=Phillies, Chicago White Sox=White Sox, San Diego Padres=Padres, Seattle Mariners=Mariners, Texas Rangers, Baltimore Orioles=Orioles, Detroit Tigers, Minnesota Twins=Twins, Cleveland Guardians=Guardians, Cincinnati Reds=Reds, Milwaukee Brewers=Brewers, Kansas City Royals=Royals, Colorado Rockies, Arizona Diamondbacks=Diamondbacks=D-backs, Pittsburgh Pirates=Pirates, Miami Marlins=Marlins, Tampa Bay Rays=Rays, Toronto Blue Jays=Blue Jays, Oakland Athletics=Athletics=A's, Los Angeles Angels=Angels, Washington Nationals=Nationals

# Name an NHL team
Montreal Canadiens=Canadiens=Habs, Toronto Maple Leafs=Maple Leafs, Boston Bruins=Bruins, New York Rangers, Chicago Blackhawks=Blackhawks, Detroit Red Wings=Red Wings, Pittsburgh Penguins=Penguins, Edmonton Oilers=Oilers, Colorado Avalanche=Avalanche, Tampa Bay Lightning=Lightning, Vegas Golden Knights=Golden Knights, Florida Panthers, Washington Capitals=Capitals, Philadelphia Flyers=Flyers, New Jersey Devils=Devils, New York Islanders=Islanders, Carolina Hurricanes=Hurricanes, Dallas Stars, St. Louis Blues, Nashville Predators=Predators, Minnesota Wild, Winnipeg Jets, Calgary Flames=Flames, Vancouver Canucks=Canucks, Seattle Kraken=Kraken, San Jose Sharks, Los Angeles Kings, Anaheim Ducks=Ducks, Ottawa Senators=Senators, Buffalo Sabres=Sabres, Columbus Blue Jackets=Blue Jackets, Utah Hockey Club=Utah Mammoth

# Name a Premier League club
Manchester United=Man United=Man U, Liverpool, Arsenal, Chelsea, Manchester City=Man City, Tottenham Hotspur=Tottenham=Spurs, Newcastle United=Newcastle, Aston Villa, West Ham United=West Ham, Everton, Leicester City=Leicester, Leeds United=Leeds, Nottingham Forest, Brighton, Wolves=Wolverhampton, Crystal Palace, Fulham, Brentford, Bournemouth, Southampton, Ipswich Town=Ipswich, Burnley, Sheffield United, Luton Town=Luton, Watford, Norwich City=Norwich, Sunderland, Middlesbrough, West Bromwich Albion=West Brom, Stoke City=Stoke

# Name a tennis Grand Slam tournament
Wimbledon, US Open, French Open=Roland Garros, Australian Open

# Name a sport
Soccer=Football, Basketball, Tennis, Baseball, Golf, Swimming, Volleyball, Hockey=Ice Hockey, Cricket, Rugby, Boxing, American Football, Table Tennis=Ping Pong, Badminton, Skiing, Snowboarding, Surfing, Skateboarding, Cycling, Running, Wrestling, Gymnastics, Martial Arts, Lacrosse, Softball, Handball, Water Polo, Rowing, Sailing, Fencing, Archery, Diving, Track and Field, Cross Country, Triathlon, Climbing, Bowling, Darts, Billiards=Pool, Snooker, Horse Racing, Figure Skating, Speed Skating, Curling, Bobsled, Luge, Karate, Judo, Taekwondo, MMA

# Name a chess piece
King, Queen, Rook=Castle, Bishop, Knight, Pawn

# Name a playing card suit
Hearts, Diamonds, Clubs, Spades

# Name a month
January, February, March, April, May, June, July, August, September, October, November, December

# Name a day of the week
Monday, Tuesday, Wednesday, Thursday, Friday, Saturday, Sunday

# Name a primary or secondary color
Red, Blue, Yellow, Green, Orange, Purple=Violet, Pink, Brown, Black, White, Gray=Grey, Cyan, Magenta, Gold, Silver, Beige, Turquoise, Navy, Maroon, Teal, Indigo, Lavender, Coral, Crimson, Scarlet, Olive, Lime, Aqua, Ivory, Tan

# Name a musical instrument
Guitar, Piano, Violin, Drums, Flute, Trumpet, Saxophone, Cello, Clarinet, Harp, Ukulele, Banjo, Harmonica, Accordion, Trombone, Tuba, Oboe, Bassoon, Viola, Double Bass, Xylophone, Bagpipes, Mandolin, Sitar, Didgeridoo, Bongo, Conga, Tambourine, Synthesizer, Organ, Keyboard, Electric Guitar, Bass Guitar, French Horn, Piccolo, Recorder, Lute, Zither, Theremin, Maracas, Gong, Cymbals, Triangle, Kalimba, Erhu, Shamisen, Koto, Tabla, Djembe, Cajon, Melodica, Kazoo

# Name a music genre
Rock, Pop, Jazz, Hip Hop=Rap, Classical, Country, Blues, Metal, Electronic=EDM, Reggae, Folk, Soul, R&B=RnB, Punk, Disco, Funk, Gospel, Opera, Techno, House, Dubstep, Indie, Alternative, Grunge, Ska, Latin, K-Pop=Kpop, Afrobeats, Bluegrass, Ambient, Trance, Drum and Bass, Salsa, Bossa Nova, Flamenco, Motown, Swing, Big Band, Lo-fi=Lofi, Hyperpop, Shoegaze, Emo, Hardcore, Trap, Drill

# Name a dance
Ballet, Hip Hop, Salsa, Tango, Waltz, Breakdance=Breaking, Jazz Dance, Tap Dance, Contemporary, Ballroom, Swing, Foxtrot, Cha Cha=Cha-Cha, Rumba, Samba, Flamenco, Belly Dance, Irish Dance, Line Dance, Square Dance, Disco, Krumping, Voguing, Lindy Hop, Charleston, Jive, Quickstep, Paso Doble, Bolero, Hula, Bharatanatyam, Kathak, Capoeira, Pole Dance, Twerking, Moonwalk, Robot, Floss, Macarena, YMCA

# Name a film genre
Comedy, Horror, Drama, Action, Romance, Thriller, Science Fiction=Sci-Fi, Fantasy, Documentary, Animation, Musical, Western, Crime, Mystery, Adventure, War, Biography, Family, Noir, Superhero, Sports, History, Satire, Parody, Disaster, Heist, Spy, Martial Arts, Coming of Age, Rom Com=Romantic Comedy, Slasher, Found Footage, Mockumentary, Film Noir

# Name a Disney animated film
Snow White, Pinocchio, Fantasia, Dumbo, Bambi, Cinderella, Alice in Wonderland, Peter Pan, Lady and the Tramp, Sleeping Beauty, One Hundred and One Dalmatians=101 Dalmatians, The Sword in the Stone, The Jungle Book, The Aristocats, Robin Hood, The Rescuers, The Fox and the Hound, The Black Cauldron, The Great Mouse Detective, Oliver and Company, The Little Mermaid, The Rescuers Down Under, Beauty and the Beast, Aladdin, The Lion King, Pocahontas, The Hunchback of Notre Dame, Hercules, Mulan, Tarzan, Fantasia 2000, Dinosaur, The Emperor's New Groove, Atlantis, Lilo and Stitch, Treasure Planet, Brother Bear, Home on the Range, Chicken Little, Meet the Robinsons, Bolt, The Princess and the Frog, Tangled, Wreck-It Ralph, Frozen, Big Hero 6, Zootopia, Moana, Ralph Breaks the Internet, Frozen 2, Raya and the Last Dragon, Encanto, Strange World, Wish, Moana 2

# Name a Studio Ghibli film
Spirited Away, My Neighbor Totoro=Totoro, Princess Mononoke, Howl's Moving Castle, Kiki's Delivery Service, Castle in the Sky, Nausicaa, Ponyo, The Wind Rises, Grave of the Fireflies, Whisper of the Heart, Porco Rosso, Only Yesterday, Pom Poko, The Cat Returns, Tales from Earthsea, From Up on Poppy Hill, The Tale of the Princess Kaguya, When Marnie Was There, The Secret World of Arrietty, Earwig and the Witch, The Boy and the Heron

# Name a Harry Potter book
Harry Potter and the Sorcerer's Stone=Philosopher's Stone, Harry Potter and the Chamber of Secrets=Chamber of Secrets, Harry Potter and the Prisoner of Azkaban=Prisoner of Azkaban, Harry Potter and the Goblet of Fire=Goblet of Fire, Harry Potter and the Order of the Phoenix=Order of the Phoenix, Harry Potter and the Half-Blood Prince=Half-Blood Prince, Harry Potter and the Deathly Hallows=Deathly Hallows

# Name a superhero
Superman, Batman, Spider-Man=Spiderman, Wonder Woman, Iron Man, Captain America, Thor, Hulk, Black Widow, Black Panther, Aquaman, Flash, Green Lantern, Wolverine, Deadpool, Doctor Strange, Captain Marvel, Scarlet Witch, Ant-Man, Hawkeye, Daredevil, Punisher, Blade, Ghost Rider, Green Arrow, Cyborg, Shazam, Robin, Nightwing, Batgirl, Supergirl, Catwoman, Storm, Cyclops, Jean Grey, Professor X, Magneto, Rogue, Gambit, Beast, Invisible Woman, Mister Fantastic, Human Torch, The Thing, Silver Surfer, Moon Knight, She-Hulk, Ms Marvel, Blue Beetle, Static Shock, Hellboy, Spawn, Invincible, Omni-Man, Homelander

# Name a Greek mythological creature
Minotaur, Cyclops, Medusa, Pegasus, Centaur, Hydra, Cerberus, Chimera, Sphinx, Griffin=Gryphon, Siren, Harpy, Satyr=Faun, Phoenix, Kraken, Basilisk, Gorgon, Typhon, Echidna, Manticore, Hippocamp, Nymph, Dryad, Naiad, Fury=Erinys, Graeae, Scylla, Charybdis, Lamia, Empusa, Orthrus, Ladon, Caucasian Eagle, Crommyonian Sow, Calydonian Boar, Stymphalian Birds, Lotus Eaters

# Name a Norse god or figure
Odin, Thor, Loki, Frigg=Frigga, Freya=Freyja, Freyr, Baldur=Balder, Tyr, Heimdall, Njord, Sif, Idun=Idunn, Bragi, Vidar, Vali, Hodr, Forseti, Hel, Fenrir, Jormungandr, Sleipnir, Ymir, Surtr, Skadi, Njordr, Aegir, Ran, Gefjon, Hermod, Magni, Modi, Norns, Valkyrie

# Name an Egyptian god or goddess
Ra=Re, Osiris, Isis, Horus, Set=Seth, Anubis, Thoth, Hathor, Bastet=Bast, Sekhmet, Sobek, Ptah, Amun=Amun-Ra, Aten, Nut, Geb, Shu, Tefnut, Nephthys, Maat, Khonsu, Bes, Taweret, Wadjet, Nekhbet, Apophis=Apep, Khepri, Atum, Seshat, Khnum, Montu, Neith, Serqet, Heqet, Anuket, Satet

# Name a bone in the human arm or hand
Humerus, Radius, Ulna, Scaphoid, Lunate, Triquetrum, Pisiform, Trapezium, Trapezoid, Capitate, Hamate, Metacarpal, Phalanx, Clavicle

# Name an ocean or sea
Pacific Ocean=Pacific, Atlantic Ocean=Atlantic, Indian Ocean, Arctic Ocean, Southern Ocean, Mediterranean Sea=Mediterranean, Caribbean Sea=Caribbean, Red Sea, Black Sea, Baltic Sea, North Sea, Arabian Sea, South China Sea, East China Sea, Bering Sea, Coral Sea, Tasman Sea, Philippine Sea, Sargasso Sea, Adriatic Sea, Aegean Sea, Ionian Sea, Tyrrhenian Sea, Caspian Sea, Dead Sea, Sea of Japan, Yellow Sea, Barents Sea, Beaufort Sea, Labrador Sea, Norwegian Sea, Irish Sea, Celtic Sea, Andaman Sea, Java Sea, Celebes Sea, Timor Sea, Ross Sea, Weddell Sea

# Name a mountain or mountain range
Everest=Mount Everest, K2, Kilimanjaro, Denali=Mount McKinley, Mont Blanc, Matterhorn, Fuji=Mount Fuji, Rainier, Whitney, Elbrus, Aconcagua, Vinson, Kosciuszko, Olympus, Vesuvius, Etna, Krakatoa, Saint Helens=Mount St Helens, Rockies=Rocky Mountains, Andes, Alps, Himalayas, Appalachians, Urals, Atlas Mountains, Pyrenees, Cascades, Sierra Nevada, Great Dividing Range, Drakensberg, Caucasus, Karakoram, Hindu Kush, Teton, Rushmore, Ben Nevis, Snowdon, Table Mountain, Kilimanjaro, Mauna Kea, McKinley

# Name a river
Nile, Amazon, Mississippi, Yangtze, Yellow River, Congo, Niger, Zambezi, Thames, Seine, Danube, Rhine, Volga, Ganges, Indus, Mekong, Colorado River, Rio Grande, Hudson, Potomac, Charles River, Seine, Loire, Po, Tiber, Seine, Shannon, Danube, Euphrates, Tigris, Jordan River, Murray, Darling, Orinoco, Parana, Uruguay River, Mackenzie, Yukon, Columbia River, Snake River, Ohio River, Missouri River, Arkansas River, Tennessee River, Seine, Seine

# Name a desert
Sahara, Gobi, Kalahari, Mojave, Sonoran, Atacama, Arabian Desert, Namib, Patagonian Desert, Great Basin, Chihuahuan, Thar, Karakum, Kyzylkum, Taklamakan, Simpson Desert, Great Victoria Desert, Gibson Desert, Painted Desert, Dasht-e Kavir, Dasht-e Lut, Negev, Sinai, Syrian Desert, Rub al Khali, Danakil, Kalahari, Colorado Desert, Great Sandy Desert, Tanami

# Name a programming language
Python, JavaScript=JS, Java, C, C++, C#, Ruby, Go=Golang, Rust, Swift, Kotlin, PHP, TypeScript, SQL, R, MATLAB, Perl, Scala, Haskell, Lua, Dart, Elixir, Erlang, Clojure, F#, Objective-C, Visual Basic, Assembly, COBOL, Fortran, Pascal, Lisp, Prolog, Scheme, Julia, Groovy, Bash, Shell, PowerShell, HTML, CSS, Solidity, VHDL, Verilog, Scratch, Logo, Forth, Ada, APL, OCaml, Racket, Nim, Crystal, Zig, Carbon, Mojo

# Name a social media platform
Facebook, Instagram, X=Twitter, TikTok, YouTube, Snapchat, LinkedIn, Reddit, Pinterest, WhatsApp, Telegram, Discord, Twitch, Tumblr, Threads, Bluesky, Mastodon, WeChat, Weibo, Line, VK, Signal, BeReal, Clubhouse, Flickr, Vimeo, Quora, Medium, Nextdoor, Truth Social, Gab, Parler, OnlyFans, Patreon, Substack

# Name a car brand
Toyota, Honda, Ford, Chevrolet=Chevy, BMW, Mercedes=Mercedes-Benz, Audi, Volkswagen=VW, Nissan, Hyundai, Kia, Tesla, Subaru, Mazda, Lexus, Porsche, Ferrari, Lamborghini, Bugatti, McLaren, Aston Martin, Jaguar, Land Rover, Volvo, Jeep, Dodge, Ram, Chrysler, Buick, Cadillac, GMC, Lincoln, Acura, Infiniti, Genesis, Mitsubishi, Suzuki, Fiat, Alfa Romeo, Maserati, Bentley, Rolls-Royce, Mini, Smart, Rivian, Lucid, Polestar, BYD, Geely, Tata, Mahindra, Peugeot, Renault, Citroen, Skoda, Seat, Opel, Saab, Hummer, Pontiac, Saturn, Oldsmobile, DeLorean

# Name a clothing brand
Nike, Adidas, Puma, Reebok, Under Armour, New Balance, Converse, Vans, Levi's=Levis, Gap, Old Navy, H&M, Zara, Uniqlo, Gucci, Louis Vuitton=LV, Chanel, Prada, Dior, Versace, Armani, Burberry, Ralph Lauren, Tommy Hilfiger, Calvin Klein, Supreme, Off-White, Balenciaga, Saint Laurent=YSL, Hermes, Fendi, Givenchy, Valentino, Bottega Veneta, Lululemon, Patagonia, North Face=The North Face, Columbia, Carhartt, Dickies, Champion, Fila, Asics, Skechers, Crocs, Birkenstock, Timberland, Dr. Martens=Doc Martens, UGG

# Name a video game
Minecraft, Tetris, Fortnite, Grand Theft Auto=GTA, Super Mario Bros=Mario, Zelda=Legend of Zelda, Pokemon, Pac-Man=Pacman, Sonic, Call of Duty, Halo, Overwatch, League of Legends, World of Warcraft, Roblox, Among Us, Animal Crossing, Stardew Valley, The Sims, Skyrim, Elden Ring, Dark Souls, Bloodborne, God of War, Uncharted, Last of Us, Red Dead Redemption, Assassin's Creed, Final Fantasy, Street Fighter, Mortal Kombat, Tekken, Super Smash Bros, Mario Kart, Pokemon Go, Candy Crush, Angry Birds, Flappy Bird, Doom, Half-Life, Portal, Counter-Strike, Valorant, Apex Legends, PUBG, Rocket League, Fall Guys, Hades, Celeste, Hollow Knight, Undertale, Terraria, Starcraft, Diablo, Civilization, Age of Empires, SimCity, RollerCoaster Tycoon, Guitar Hero, Wii Sports, Duck Hunt, Space Invaders, Donkey Kong, Metroid, Kirby, Mega Man, Castlevania, Resident Evil, Silent Hill, Metal Gear, Kingdom Hearts, Persona, Chrono Trigger, Earthbound, Okami, Journey, Limbo, Inside, Braid, Fez, Cuphead, Celeste, Shovel Knight, Dead Cells, Slay the Spire, Balatro, Vampire Survivors

# Name a board game
Chess, Checkers, Monopoly, Scrabble, Clue=Cluedo, Risk, Battleship, Connect Four, Candy Land, Sorry, Trouble, Operation, Twister, Jenga, Uno, Cards Against Humanity, Catan=Settlers of Catan, Ticket to Ride, Pandemic, Carcassonne, Codenames, Azul, Wingspan, Terraforming Mars, Gloomhaven, Scythe, 7 Wonders, Dominion, Puerto Rico, Agricola, Power Grid, Splendor, King of Tokyo, Sushi Go, Exploding Kittens, Wavelength, Dixit, Mysterium, Betrayal at House on the Hill, Mansions of Madness, Arkham Horror, Eldritch Horror, Twilight Imperium, Root, Everdell, Spirit Island, Brass Birmingham, Concordia, Viticulture, Great Western Trail, Lost Ruins of Arnak, Dune Imperium, Cascadia, The Crew, Just One, Wavelength, Decrypto, Skull, Love Letter, Coup, The Resistance, Avalon, Secret Hitler, One Night Ultimate Werewolf, Werewolf, Mafia, Pictionary, Taboo, Scattergories, Boggle, Yahtzee, Backgammon, Go, Mahjong, Mancala, Othello=Reversi, Stratego, Axis and Allies, Diplomacy, Shogi, Xiangqi, Hive, Blokus, Qwirkle, Sequence, Rummikub, Skip-Bo, Phase 10, Uno, Exploding Kittens

# Name a dog breed
Labrador Retriever=Labrador=Lab, Golden Retriever, German Shepherd, French Bulldog, Bulldog, Poodle, Beagle, Rottweiler, Dachshund, German Shorthaired Pointer, Pembroke Welsh Corgi=Corgi, Australian Shepherd, Yorkshire Terrier=Yorkie, Boxer, Cavalier King Charles Spaniel, Doberman Pinscher=Doberman, Great Dane, Miniature Schnauzer, Siberian Husky=Husky, Bernese Mountain Dog, Shih Tzu, Boston Terrier, Pomeranian, Havanese, Shetland Sheepdog=Sheltie, Brittany, English Springer Spaniel, Cocker Spaniel, Miniature American Shepherd, Border Collie, Basset Hound, Newfoundland, Vizsla, Belgian Malinois, Mastiff, Chihuahua, Pug, Maltese, Collie, Weimaraner, Shiba Inu, Bichon Frise, Akita, Bloodhound, Bullmastiff, Papillon, Bull Terrier, Scottish Terrier, Chow Chow, Dalmatian, Saint Bernard, Whippet, Samoyed, Airedale Terrier, Chesapeake Bay Retriever, Greyhound, Italian Greyhound, Afghan Hound, Borzoi, Saluki, Basenji, Rhodesian Ridgeback, Irish Setter, English Setter, Gordon Setter, Pointer, Weimaraner, Vizsla, Wirehaired Pointing Griffon, Spinone Italiano, Lagotto Romagnolo, Nova Scotia Duck Tolling Retriever, Flat-Coated Retriever, Curly-Coated Retriever, Irish Wolfhound, Scottish Deerhound, Great Pyrenees, Komondor, Kuvasz, Anatolian Shepherd, Kangal, Tibetan Mastiff, Leonberger, Newfoundland, Landseer, Greater Swiss Mountain Dog, Appenzeller, Entlebucher, Bernese, Australian Cattle Dog=Blue Heeler, Kelpie, Border Terrier, Cairn Terrier, West Highland White Terrier=Westie, Norfolk Terrier, Norwich Terrier, Norwich, Skye Terrier, Dandie Dinmont Terrier, Bedlington Terrier, Kerry Blue Terrier, Soft Coated Wheaten Terrier, Irish Terrier, Welsh Terrier, Lakeland Terrier, Fox Terrier, Manchester Terrier, Rat Terrier, Toy Fox Terrier, Miniature Pinscher, Affenpinscher, Brussels Griffon, Chinese Crested, Xoloitzcuintli=Xolo, Peruvian Inca Orchid, Thai Ridgeback, Phu Quoc Ridgeback, Azawakh, Sloughi, Cirneco dell Etna, Ibizan Hound, Pharaoh Hound, Portuguese Podengo, Otterhound, Petit Basset Griffon Vendeen, Grand Basset Griffon Vendeen, Basset Fauve de Bretagne, Harrier, Beagle, Basset, Plott Hound, Black and Tan Coonhound, Treeing Walker Coonhound, Redbone Coonhound, Bluetick Coonhound, American Foxhound, English Foxhound, Norwegian Elkhound, Swedish Vallhund, Finnish Spitz, Icelandic Sheepdog, Norwegian Lundehund, Danish Swedish Farmdog, Swedish Lapphund, Finnish Lapphund, Lapponian Herder, Puli, Pumi, Komondor, Mudi, Kuvasz, Pumi, Bergamasco, Polish Lowland Sheepdog, Bearded Collie, Old English Sheepdog, Shetland Sheepdog, Collie, Australian Shepherd, Miniature American Shepherd, Catahoula Leopard Dog, Carolina Dog, American Eskimo Dog, Keeshond, Schipperke, Chow Chow, Eurasier, Shiba Inu, Akita, Hokkaido, Kai Ken, Kishu Ken, Shikoku, Japanese Spitz, Japanese Chin, Pekingese, Pug, Shih Tzu, Lhasa Apso, Tibetan Spaniel, Tibetan Terrier, Chinese Shar-Pei=Shar Pei, Chow, Pekingese

# Name a fruit
Apple, Banana, Orange, Strawberry, Grape, Mango, Pineapple, Watermelon, Blueberry, Pear, Peach, Lemon, Cherry, Raspberry, Lime, Plum, Blackberry, Papaya, Pomegranate, Coconut, Avocado, Cantaloupe, Grapefruit, Apricot, Fig, Cranberry, Passion Fruit, Honeydew, Tangerine, Nectarine, Guava, Lychee, Date Fruit=Date Palm Fruit, Clementine, Mandarin, Olive, Kiwi, Dragon Fruit, Tomato, Star Fruit, Persimmon, Kumquat, Durian, Jackfruit, Plantain, Quince, Rambutan, Gooseberry, Mulberry, Elderberry, Boysenberry, Tamarind, Currant, Mangosteen, Pomelo, Acai, Rhubarb, Satsuma, Yuzu, Blood Orange, Huckleberry, Prickly Pear, Longan, Breadfruit, Lingonberry, Loganberry, Cloudberry, Soursop, Loquat, Cherimoya, Sapodilla, Pawpaw, Ugli Fruit, Feijoa, Cape Gooseberry, Salak, Jabuticaba, Buddha's Hand, Medlar, Ackee, Damson, Finger Lime, Kiwano, Tamarillo, Bergamot, Santol, Langsat, Salmonberry, Thimbleberry, Serviceberry, Juneberry, Chokecherry, Elderberry, Mulberry, Marionberry, Tayberry, Jostaberry, Gooseberry, Currant, Cranberry, Lingonberry, Bilberry, Whortleberry, Huckleberry, Cloudberry, Salmonberry, Boysenberry, Loganberry, Youngberry, Olallieberry, Marionberry, Dewberry, Wineberry, Salmonberry, Thimbleberry, Salmonberry

# Name a type of cheese
Cheddar, Mozzarella, Parmesan, Swiss Cheese, American Cheese, Brie, Gouda, Blue Cheese, Feta, Provolone, Goat Cheese, Cream Cheese, Ricotta, Pepper Jack, Cottage Cheese, Camembert, Monterey Jack, Colby, Gruyere, Havarti, Gorgonzola, Halloumi, Manchego, Edam, Mascarpone, Stilton, Roquefort, Asiago, Burrata, Emmental, Paneer, Pecorino Romano, String Cheese, Muenster, Red Leicester, Wensleydale, Queso Fresco, Fontina, Raclette, Cotija, Limburger, Boursin, Jarlsberg, Taleggio, Double Gloucester, Oaxaca, Grana Padano, Neufchatel, Comte, Port Salut, Reblochon, Caerphilly, Cheshire, Lancashire, Quark, Chevre, Bocconcini, Scamorza, Epoisses, Casu Marzu, Brunost, Cabrales, Morbier, Stinking Bishop, Idiazabal, Mimolette, Caciocavallo, Vacherin, Tilsit, Stracchino, Yarg, Livarot, Appenzeller, Beaufort, Tomme, Ossau-Iraty, Mahon, Tetilla, San Simon, Roncal, Idiazabal, Majorero, Palmero, Ibores, Torta del Casar, Murcia al Vino, Cabrales, Picón, Gamoneu, Afuega'l Pitu, Cabrales
'''

# The fruit and cheese blocks above repeat the existing prompts, so the builder
# keeps the first copy. Drop those two repeats and keep the new prompts only.
keep = []
seen = set()
for block in blocks:
    title = block.split("\n", 1)[0]
    if title.lower() not in seen:
        seen.add(title.lower())
        keep.append(block)

for block in EXTRA.strip().split("\n# "):
    block = block.strip()
    if not block.startswith("# "):
        block = "# " + block
    title = block.split("\n", 1)[0].lower()
    if title in seen or title in {"# name a fruit", "# name a type of cheese", "# name a dog breed", "# name a programming language", "# name a board game", "# name a dance"}:
        continue
    # Skip tiny closed sets that cannot support a dive prompt.
    answers = block.split("\n", 1)[1] if "\n" in block else ""
    if answers.count(",") + 1 < 6:
        continue
    seen.add(title)
    keep.append(block)

(ROOT / "data" / "more.txt").write_text("\n".join(keep) + "\n")
print(len(keep), "extra prompts")
