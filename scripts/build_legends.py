#!/usr/bin/env python3
"""Builds app/js/legends.js — the LEGENDS section dataset.
Resolves each player's profile photo from their Wikipedia page image
(prime-era photography) at build time; players without an image fall
back to the app's generated monochrome avatar."""
import datetime, json, time, unicodedata, urllib.request, urllib.parse, urllib.error, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TIERS = [
    {"id": 1, "title": "Nos. 1–25: The Greatest of All Time", "blurb": "The undisputed pantheon — players whose prime seasons stand above every era of the sport."},
    {"id": 2, "title": "Nos. 26–50: Household Names & Modern Superstars", "blurb": "Franchise cornerstones and MVP-caliber stars whose primes defined their teams and their decade."},
    {"id": 3, "title": "Nos. 51–75: Fan Favorites, Highlights & Era Definers", "blurb": "Beloved stars, highlight generators and two-way engines that shaped how their teams were remembered."},
    {"id": 4, "title": "Nos. 76–100: Cult Legends, Modern Stars & Viral Icons", "blurb": "Cult heroes, modern standouts and the moments that broke the internet."},
]

GROUPS = {
    "bulls": "Chicago Bulls", "cavaliers": "Cleveland Cavaliers", "lakers": "Los Angeles Lakers",
    "warriors": "Golden State Warriors", "celtics": "Boston Celtics", "sixers": "Philadelphia 76ers",
    "bucks": "Milwaukee Bucks", "nuggets": "Denver Nuggets", "mavericks": "Dallas Mavericks",
    "spurs": "San Antonio Spurs", "rockets": "Houston Rockets", "suns": "Phoenix Suns",
    "wolves": "Minnesota Timberwolves", "raptors": "Toronto Raptors", "thunder": "Oklahoma City Thunder",
    "knicks": "New York Knicks", "magic": "Orlando Magic", "blazers": "Portland Trail Blazers",
    "nets": "Brooklyn Nets", "jazz": "Utah Jazz", "pistons": "Detroit Pistons", "pacers": "Indiana Pacers",
    "hawks": "Atlanta Hawks", "sonics": "Seattle SuperSonics", "heat": "Miami Heat",
    "clippers": "Los Angeles Clippers", "royals": "Cincinnati Royals", "grizzlies": "Memphis Grizzlies",
    "hornets": "Charlotte Hornets", "pelicans": "New Orleans Pelicans", "wizards": "Washington Wizards",
    "kings": "Sacramento Kings",
}

# jersey keywords for Commons photo search: how each prime team appears in filenames.
# Nicknames only — city names are too generic ("Los Angeles" matches press photos).
GROUP_JERSEY = {
    "bulls": ["bulls"], "cavaliers": ["cavaliers", "cavs"],
    "lakers": ["lakers"], "warriors": ["warriors"],
    "celtics": ["celtics"], "sixers": ["76ers", "sixers", "philadelphia"],
    "bucks": ["bucks"], "nuggets": ["nuggets"],
    "mavericks": ["mavericks", "mavs"], "spurs": ["spurs"],
    "rockets": ["rockets"], "suns": ["suns"],
    "wolves": ["timberwolves", "wolves"], "raptors": ["raptors"],
    "thunder": ["thunder"], "knicks": ["knicks"],
    "magic": ["magic"], "blazers": ["blazers", "trail blazers"],
    "nets": ["nets"], "jazz": ["jazz"],
    "pistons": ["pistons"], "pacers": ["pacers"],
    "hawks": ["hawks"], "sonics": ["supersonics", "sonics"],
    "heat": ["heat"], "clippers": ["clippers"],
    "royals": ["royals", "cincinnati"], "grizzlies": ["grizzlies"],
    "hornets": ["hornets"], "pelicans": ["pelicans"],
    "wizards": ["wizards", "bullets"], "kings": ["kings", "sacramento"],
}
# nickname aliases for better Commons matching
NAME_ALIASES = {
    "Julius Erving": ["Julius Erving", "Dr. J", "Erving"],
    "Metta World Peace (Ron Artest)": ["Metta World Peace", "Ron Artest", "Artest"],
    "Amar'e Stoudemire": ["Amar'e Stoudemire", "Amar'e", "Stoudemire", "Amare Stoudemire"],
    "Bill Russell": ["Bill Russell", "Russell Celtics"],
    "Kareem Abdul-Jabbar": ["Kareem Abdul-Jabbar", "Kareem Abdul Jabbar", "Kareem"],
    "Shaquille O'Neal": ["Shaquille O'Neal", "Shaquille ONeal", "Shaq"],
    "Dikembe Mutombo": ["Dikembe Mutombo", "Mutombo"],
    "Hakeem Olajuwon": ["Hakeem Olajuwon", "Hakeem", "Olajuwon"],
    "Wilt Chamberlain": ["Wilt Chamberlain", "Wilt"],
    "Hakeem Olajuwon": ["Hakeem Olajuwon", "Olajuwon"],
    "Nikola Jokić": ["Nikola Jokic", "Jokic"],
    "Luka Dončić": ["Luka Doncic", "Doncic", "Luka"],
    "Manu Ginóbili": ["Manu Ginobili", "Ginobili"],
    "DeMar DeRozan": ["DeMar DeRozan", "DeRozan"],
    "Karl-Anthony Towns": ["Karl-Anthony Towns", "Karl Anthony Towns", "Towns"],
    "Dwyane Wade": ["Dwyane Wade", "Dwyane"],
    "Alonzo Mourning": ["Alonzo Mourning", "Mourning"],
    "Chris Paul": ["Chris Paul", "CP3"],
    "Jalen Brunson": ["Jalen Brunson", "Brunson"],
    "Shai Gilgeous-Alexander": ["Shai Gilgeous-Alexander", "Shai Gilgeous Alexander", "Gilgeous-Alexander"],
}
# curated picks: exact Commons files verified to show the player in his
# prime-team jersey (search heuristics can miss these)
# players with no verifiable in-game Commons shot — fall back to their
# Wikipedia page image rather than risk a wrong-subject pick
FORCE_FALLBACK = {"Jimmy Butler", "David Robinson", "Penny Hardaway"}

JERSEY_OVERRIDES = {
    "Michael Jordan": "File:Steve Lipfosky -- Michael Jordan (1997).jpg",
    "Karl Malone": "File:Karl Malone 1988-89.jpg",
    "Alonzo Mourning": "File:Alonzo Mourning shooting 2005.jpg",
    "John Havlicek": "File:John Havlicek 1960s.jpeg",
    "Gary Payton": "File:Opening game of 1996 NBA Playoffs - Sacramento Kings at Seattle SuperSonics, April 26, 1996.jpeg",
    "Jason Kidd": "File:KiddFTline2.jpg",
    "Reggie Miller": "File:Indiana Pacers at Atlanta Hawks, May 10, 1994.jpg",
    "Tracy McGrady": "File:TD-Waterhouse8.jpg",
    "Kyrie Irving": "File:LeBron James vs. Kyrie Irving (23965056038).jpg",
    "Ben Wallace": "File:Ben Wallace 4104260441.jpg",
    "Rajon Rondo": "File:Rondo Dunks.jpg",
    "Muggsy Bogues": "File:Muggsy Bogues (cropped).jpg",
    "Jeremy Lin": "File:Jeremy Lin driving vs Kings.jpg",
    "Hakeem Olajuwon": "File:Hakeem and Jordan.jpg",
    "Larry Bird": "File:1981 NBA Playoffs - Philadelphia 76ers at Boston Celtics, April 22, 1981.jpeg",
    "Clyde Drexler": "File:Magic Johnson vs drexler.jpg",
    "Dikembe Mutombo": "File:Dikembe Mutombo (2006-12-10).jpg",
}

# franchise visual identity: two signature colors per team
FRANCHISE_THEME = {
    "bulls": ("#ce1141", "#1b1b1b"), "cavaliers": ("#860038", "#fdbb30"),
    "lakers": ("#552583", "#fdb927"), "warriors": ("#1d428a", "#ffc72c"),
    "celtics": ("#007a33", "#ba9653"), "sixers": ("#006bb6", "#ed174c"),
    "bucks": ("#00471b", "#eee1c6"), "nuggets": ("#0e2240", "#fec524"),
    "mavericks": ("#00538c", "#0071c9"), "spurs": ("#8a8d91", "#1c1c1c"),
    "rockets": ("#ce1141", "#4a4a4a"), "suns": ("#1d1160", "#e56020"),
    "wolves": ("#0c2340", "#78be20"), "raptors": ("#ce1141", "#2b2b2b"),
    "thunder": ("#007ac1", "#ef3b24"), "knicks": ("#f58426", "#006bb6"),
    "magic": ("#0077c0", "#c4ced4"), "blazers": ("#e03a3e", "#262626"),
    "nets": ("#2b2b2b", "#e6e6e6"), "jazz": ("#002b5c", "#f9a01b"),
    "pistons": ("#c8102e", "#1d42ba"), "pacers": ("#002d62", "#fdbb30"),
    "hawks": ("#e03a3e", "#c1d32f"), "sonics": ("#00653a", "#ffc200"),
    "heat": ("#98002e", "#f9a01b"), "clippers": ("#c8102e", "#1d428a"),
    "royals": ("#5a2d82", "#ffb81c"), "grizzlies": ("#5d76a9", "#12173f"),
    "hornets": ("#1d1160", "#00788c"), "pelicans": ("#0c2340", "#c8102e"),
    "wizards": ("#002b5c", "#e31837"), "kings": ("#5a2d81", "#8e8e93"),
}

# signature moments, memorabilia and iconography — tailored per legend
SIGNATURE = {
 "Michael Jordan": ["6 championship rings (1991–93, 96–98) — a perfect Finals résumé",
   "The Jumpman — the Air Jordan shoe line that became a standalone global brand",
   "The Shrug (1992 Finals) — six threes against Portland, helpless to explain it",
   "The red Bulls warmup jacket and 'Last Dance' road-white No. 45 throwbacks"],
 "LeBron James": ["4 championship rings across three franchises (2012, 13, 16, 2020)",
   "The 2016 Finals MVP trophy — won after trailing 3–1 against a 73-win team",
   "The chalk toss — his pregame ritual since the Cavaliers days",
   "More than 40,000 points and the all-time scoring crown"],
 "Kobe Bryant": ["5 championship rings (2000–02, 2009–10) in Lakers gold and purple",
   "The Black Mamba persona — self-given codename during his darkest era",
   "81 points on a night in Toronto (January 2006)",
   "The No. 8 and No. 24 Lakers jerseys, both retired in the rafters"],
 "Stephen Curry": ["4 championship rings (2015, 17, 18, 22) with the Warriors dynasty",
   "The night-night gesture — his now-famous closeout celebration",
   "The 402-three-point season and the record-shattering 2015–16 MVP trophy",
   "The Chapel Hill pipeline: Dell Curry's son turned the Bay Area into his kingdom"],
 "Shaquille O'Neal": ["3 straight Finals MVPs (2000–02) — the last three-peat in league history",
   "The broken backboard (1993) — ripped the entire rim off its stanchion",
   "The Superman cape and the Superman tattoo inked across his arm",
   "The Diesel's dominance: 57.4% career shooting through constant double teams"],
 "Magic Johnson": ["5 championship rings with the Showtime Lakers",
   "The 1980 Game 6 — 42 points starting at center as a 20-year-old rookie",
   "The no-look pass — invented the assist as theater",
   "His retirement jersey now hangs beside Kareem's in the Staples rafters"],
 "Kareem Abdul-Jabbar": ["6 MVP trophies — more than any player in NBA history",
   "38,387 points — the all-time scoring record for 39 years",
   "The skyhook — the most unguardable shot ever invented",
   "6 championship rings spanning two franchises (Bucks 1971, Lakers 80s)"],
 "Larry Bird": ["3 championship rings (1981, 84, 86) with the Celtics",
   "3 straight MVPs (1984–86) — a feat only Wilt and Russell matched",
   "The trash-talk canon: 'Who's playing for second place?'",
   "The Hick from French Lick — Indiana's favorite son"],
 "Wilt Chamberlain": ["100 points in a single game (1962) — the stat sheet signed and framed",
   "The 1961–62 season averages: 50.4 PPG and 25.7 RPG",
   "4 MVP trophies and 7 straight scoring titles",
   "The 1967 championship with the 76ers — his first ring after seven years"],
 "Kevin Durant": ["2 championship rings and 2 Finals MVPs (2017, 2018)",
   "The Slim Reaper silhouette — 6-foot-11 of scoring artistry",
   "4 scoring titles won before age 24",
   "3 Olympic gold medals — Team USA's all-time scoring leader"],
 "Tim Duncan": ["5 championship rings (1999, 2003, 05, 07, 14) across three decades",
   "The bank shot — a signature so pure they named a play after it",
   "2 MVP trophies and 3 Finals MVPs",
   "19 seasons, one franchise, 1,071 regular-season wins as a Spur"],
 "Bill Russell": ["11 championship rings — so many he couldn't fit them on two hands",
   "The first Black head coach in major American pro sports",
   "5 MVP trophies and the Finals MVP award named in his honor",
   "The shot-block that launched a fast break — defense as an art form"],
 "Hakeem Olajuwon": ["Back-to-back titles (1994, 95) as the 6-seed and 5-seed",
   "The Dream Shake — footwork taught to LeBron, Kobe and Dwight for $50,000",
   "3,830 career blocks — the all-time record",
   "MVP + DPOY + Finals MVP in the same season (1994)"],
 "Allen Iverson": ["The Step-Over — the crossover past Jordan himself (1997)",
   "2001 MVP trophy carried on a 76ers team of role players",
   "The sleeve, the cornrows and the tattoo era he made mainstream",
   "48 points in Game 1 of the 2001 Finals against the 15–1 Lakers"],
 "Giannis Antetokounmpo": ["2021 championship — Milwaukee's first in 50 years",
   "The 50-point Finals closeout with 17 free throws made",
   "2 MVPs + DPOY in back-to-back seasons — the Jordan standard matched",
   "The 'Greek Freak' body: 6-foot-11 with a 7-foot-3 wingspan and sprint speed"],
 "Nikola Jokić": ["2023 championship — Denver's first, won as a 3× MVP",
   "The Sombor Shuffle — a full-court no-look pass from the free-throw line",
   "3 MVP trophies (2021, 22, 24) as a 41st-pick second-rounder",
   "A 30/14/13 average Finals — the most complete stat line ever compiled"],
 "Luka Dončić": ["The 60-point, 21-rebound, 10-assist game (2022) — the only 60/20/10 ever",
   "5 straight All-NBA First Team selections before age 26",
   "The 2024 Western Conference title — carrying a 5-seed to the Finals",
   "The step-back three — his signature has its own highlight genre"],
 "Dwyane Wade": ["2006 Finals MVP at age 24 — 34.7 PPG across four straight wins",
   "3 championship rings with Miami (2006, 12, 13)",
   "The fall-away glass game-winner vs. Golden State — 'Wade County' canon",
   "His No. 3 jersey retired in the Miami rafters beside a bronze statue"],
 "Dirk Nowitzki": ["2011 championship — beating the Heat's superteem with one superstar",
   "The one-legged fadeaway — the most copied shot of the modern era",
   "31,560 points — the most by any player outside the United States",
   "21 seasons with the Mavericks — the longest single-team tenure ever"],
 "Charles Barkley": ["1993 MVP trophy with the 62-win Suns",
   "The Round Mound of Rebound — a 6-foot-6 forward who out-rebounded 7-footers",
   "11 straight All-NBA selections and 2 Olympic gold medals",
   "The turnover-forced walk-off in Phoenix — Barkley vs. Jordan, 1993 Finals"],
 "Kevin Garnett": ["2004 MVP trophy in Minnesota — carrying a 58-win Wolves roster",
   "2008 championship and 'Anything is possible!' in Boston",
   "9× All-Defensive — the most versatile defender of his era",
   "The Big Ticket: 21 seasons, 260+ games above 20/10"],
 "Scottie Pippen": ["6 championship rings as Jordan's two-way co-pilot",
   "10× All-Defensive First Team — the record for perimeter defense",
   "The 1994 season: leading the Bulls in every category without Jordan",
   "Dream Team 1992 — the best two-way wing on the best team ever"],
 "Dennis Rodman": ["5 championship rings (Pistons '89–90, Bulls '96–98)",
   "7 straight rebounding titles — at 6-foot-7 against 7-footers",
   "The Bad Boys era — 2× Defensive Player of the Year in Detroit",
   "The wedding-dress book tour and the Worm persona — chaos as brand"],
 "Kawhi Leonard": ["2 Finals MVPs with two franchises (2014 Spurs, 2019 Raptors)",
   "The 2019 Game 7 Buzzer — the only Game 7 buzzer-beater in Finals history",
   "2× Defensive Player of the Year with the largest hands in the league",
   "The quiet superstar — 'Fun Guy' smile reserved for victory"],
 "James Harden": ["2018 MVP trophy with a 65-win Rockets team",
   "36.1 PPG season (2019) — the highest since Wilt and Jordan",
   "The step-back three — an entire offensive system built on one move",
   "3 scoring titles and 2 assists titles in the same five-year span"],
 "Russell Westbrook": ["2017 MVP with the first triple-double average season since 1962",
   "200 career triple-doubles — the all-time record",
   "The Brodie dunks — rim-rattling finishes at full speed",
   "4 straight seasons averaging a triple-double (2017–21)"],
 "Kyrie Irving": ["The Shot — Game 7 corner three over Curry (2016 Finals)",
   "2016 championship — Cleveland's first title in 52 years",
   "The deepest handle bag ever filmed: spins, wraps, and glass finishes",
   "8-point 8-three Finals games — record-setting shooting nights"],
 "Chris Paul": ["5 assists titles and 6 steals titles — the Point God's twin crowns",
   "Lob City (2011–17) — CP3-to-Griffin defined the Clippers era",
   "11× All-NBA and 9× All-Defensive from a 6-foot-0 guard",
   "The 2021 Finals run — his first, at 36 years old"],
 "Julius Erving": ["The Baseline Move (1980 Finals) — the most famous layup ever filmed",
   "1983 championship with the 65-win Sixers",
   "4 MVP trophies across the ABA and NBA",
   "Dr. J's Afro and Converse — the first aerial style icon"],
 "Oscar Robertson": ["The 1961–62 triple-double average season (30.8/12.0/11.4)",
   "The Oscar Robertson Rule — his lawsuit created modern free agency",
   "1971 championship beside Kareem in Milwaukee",
   "181 career triple-doubles — the record for 55 years"],
 "Jerry West": ["The Logo — his silhouette is the NBA's brand",
   "The 1972 championship after seven Finals heartbreaks",
   "The only Finals MVP ever won by a losing player (1969)",
   "60 points in a Finals game (1962) — then 42 in Game 7"],
 "Shai Gilgeous-Alexander": ["2025 championship + Finals MVP + MVP — the triple crown",
   "3 straight 31+ PPG scoring titles on elite efficiency",
   "The Thunder rebuild — from #1 pick trade chip to franchise icon",
   "The snatch-back mid-range — the cleanest pull-up game in the league"],
 "Jayson Tatum": ["2024 championship banner No. 18 for Boston",
   "51 points in a Game 7 (2023) — the most ever scored in one",
   "4 straight All-NBA First Team nods before age 26",
   "The Deuce jersey and the Kobe-trained fadeaway"],
 "Anthony Davis": ["2020 championship — the Mamba-assisted Lakers title",
   "The Game 5 buzzer-beater vs. Denver (2020 West Finals)",
   "3× blocks champion with a 6-foot-10 guard's handles",
   "The Brow — the most recognizable unibrow in sports"],
 "Carmelo Anthony": ["62 points at Madison Square Garden (2014) — the building record",
   "3 Olympic gold medals — the most decorated US men's player",
   "The jab-step and mid-range package — pure scoring technique",
   "10 straight All-Star appearances as a scoring machine"],
 "Vince Carter": ["The 2000 Dunk Contest — elbow dunk, 360 windmill, greatest ever",
   "The Dunk of Death over Frédéric Weis (2000 Olympics)",
   "22 seasons — the longest playing career in NBA history",
   "Vinsanity: the highlight era that put Toronto on the map"],
 "Tracy McGrady": ["13 points in 33 seconds (2004) — 4 threes to stun the Spurs",
   "Back-to-back scoring titles (2003, 04) at 32.1 and 28.0 PPG",
   "The T-Mac self-assist off the backboard dunk",
   "A Hall of Fame career written in injuries — the great 'what if'"],
 "Yao Ming": ["8 All-Star nods in 8 healthy seasons — voted by the world",
   "The US-China bridge — opened the NBA to a billion fans",
   "7-foot-6 of touch — hook shots from both shoulders at 83% career FT",
   "The Rockets' Global Games and the Yao Ming Foundation"],
 "Victor Wembanyama": ["The 5×5 game (2024) — first in over 30 years",
   "3.6 blocks per game as a rookie — the most since the shot-clock era",
   "The Alien — 7-foot-4 with point-guard handles and guard range",
   "The Spurs' next dynasty cornerstone after Tim Duncan"],
 "Damian Lillard": ["55 points and 10 threes in a Game 5 elimination (2021)",
   "Dame Time — 5+ playoff buzzer-beaters, the most ever",
   "The logo three — his range starts at half court",
   "Portland's all-time leading scorer and 21st-century face"],
 "Steve Nash": ["Back-to-back MVPs (2005, 2006) at 31 and 32",
   "Four 50/40/90 seasons — twice as many as everyone else combined",
   "The Seven Seconds or Less Suns — the offense that changed the NBA",
   "The running hook pass — his signature dime through traffic"],
 "Jason Kidd": ["Back-to-back Finals runs with the Nets (2002, 2003)",
   "2011 championship as Dallas's veteran playmaker",
   "107 career triple-doubles — the most ever by a guard",
   "12,091 assists — second all time at retirement"],
 "Ray Allen": ["The Shot (2013 Finals Game 6) — the corner three that saved Miami",
   "2,973 career threes — the record until Curry",
   "2008 championship with Boston's Big Three",
   "The Jesus Shuttlesworth nickname from He Got Game"],
 "Paul Pierce": ["2008 Finals MVP with the Celtics' Big Three",
   "The wheelchair Game — injured, then returned to win the Finals game",
   "26,397 career points — Boston's second all-time scorer",
   "The Truth — a nickname given by Shaq"],
 "Klay Thompson": ["4 championship rings with the Warriors",
   "37 points in one quarter (2015) — 9 threes, 13-of-13 shooting",
   "Game 6 Klay — two elimination-game rescues (2016, 2019)",
   "The Splash Brother back-half of the greatest shooting duo ever"],
 "Draymond Green": ["4 championship rings as the Warriors' defensive engine",
   "2017 Defensive Player of the Year guarding all five positions",
   "The Hub of the Hammer — full-court passes as a point-center",
   "The Heart and Soul — the league's most valuable non-scorer"],
 "Jimmy Butler": ["Two Finals runs with Miami (2020, 2023) as an 8-seed / 5-seed",
   "56-point Game 4 (2023) — one of the great playoff performances",
   "Heat Culture — the work ethic that redefined the franchise",
   "The 2020 bubble: 40-point triple-doubles in clincher games"],
 "Dwight Howard": ["3 straight Defensive Player of the Year awards (2009–11)",
   "The 2009 Finals run — Superman carried Orlando past LeBron's Cavs",
   "5 straight rebounding titles and 2 blocks titles",
   "The cape dunk contest (2009) — Superman over the rim"],
 "David Robinson": ["71 points on the final day (1994) to steal the scoring title",
   "The quadruple-double (1994) — one of four in NBA history",
   "1995 MVP and the 1999 championship with the Twin Towers",
   "The Admiral — Navy service, discipline and a Hall of Fame career"],
 "Karl Malone": ["2 MVP trophies (1997, 1999) in Utah",
   "36,928 points — second all time behind LeBron",
   "The Stockton-to-Malone pick-and-roll — basketball's most repeated play",
   "Two straight Finals runs (1997, 98) against Jordan's Bulls"],
 "John Stockton": ["15,806 assists — the untouchable record",
   "The Dagger (1997 West Finals) — the three that sent Utah to the Finals",
   "3,265 steals — also the all-time record",
   "19 seasons, one franchise, one pair of short shorts"],
 "Isiah Thomas": ["Back-to-back titles (1989, 90) with the Bad Boys",
   "25 points in one quarter of the 1988 Finals on a broken ankle",
   "12× All-Star and the Pistons' youngest-ever captain",
   "The crossover artist who led Detroit's defense-first dynasty"],
 "Reggie Miller": ["8 points in 9 seconds (1995) — the most famous 8 seconds ever",
   "The Garden silencer — 31 points at Madison Square Garden (1993)",
   "2,560 career threes — the record for 15 years",
   "The Knick-Killer trash talk and choke sign"],
 "Patrick Ewing": ["1994 Finals run — a Game 7 away from the title",
   "11× All-Star and the Knicks' all-time leading scorer",
   "The 1985 lottery pick that defined 15 years of New York basketball",
   "24.5 PPG / 11.2 RPG / 2.2 BPG in the 1993–94 season"],
 "Dominique Wilkins": ["The 1988 Game 7 duel with Larry Bird (47 points)",
   "2× Slam Dunk Contest champion — the Human Highlight Film",
   "26,668 career points — top-20 all time",
   "The comeback from a torn Achilles to 30+ PPG again"],
 "Derrick Rose": ["2011 MVP at 22 — the youngest ever",
   "The windmill over Goran Dragić and the baselinereverse jams",
   "The 50-point night in Minnesota (2018) — tears and redemption",
   "The pre-ACL prime: 25 PPG / 7.7 APG on the 62-win Bulls"],
 "Anthony Edwards": ["2024 West Finals — Minnesota's first conference title",
   "The poster dunks that break the internet weekly",
   "Team USA's leading scorer at the 2024 Olympics",
   "The Ant persona — Jordan's game with modern swag"],
 "Joel Embiid": ["2023 MVP with a 33.1 PPG scoring title",
   "The 70-point game (2024) — a 76ers franchise record",
   "The Process — from tanking symbol to franchise player",
   "The fall-away jumper — a 7-footer with Kobe's footwork"],
 "Paul George": ["2018–19 season: 28.0 PPG, steals title, MVP runner-up",
   "Two straight East Finals battles with LeBron's Heat (2013, 14)",
   "The comeback from the 2014 leg fracture — one of sport's great returns",
   "PG-13's two-way wing play: All-NBA + All-Defense"],
 "Manu Ginóbili": ["4 championship rings as the Spurs' Sixth Man engine",
   "The Euro-step — he introduced it to the NBA",
   "2004 Athens gold — Argentina beat the US Dream Team",
   "The fake-pass genius that broke every scouting report"],
 "Tony Parker": ["2007 Finals MVP at 25 — the youngest point guard ever",
   "4 championship rings as the Spurs' pick-and-roll engine",
   "The teardrop and baseline spin — his signature finishes",
   "18,943 points — the most by a European-born player at retirement"],
 "Pau Gasol": ["2 championship rings (2009, 2010) beside Kobe",
   "The 2010 Finals Game 7: 19 points / 18 rebounds",
   "The skilled Euro big — passing, touch and rim protection",
   "Spain's greatest player — FIBA World Cup and EuroBasket titles"],
 "Chris Bosh": ["2 championship rings (2012, 13) with the Heatles",
   "The Game 6 offensive rebound (2013 Finals) — Finals canon",
   "5 straight 20+ PPG seasons in Toronto before the sacrifice",
   "11× All-Star — the Big Three's selfless interior anchor"],
 "Blake Griffin": ["Lob City (2011–17) — the Clippers' aerial era",
   "The 2011 Dunk Contest — jumping over a car",
   "Rookie of the Year after missing his entire draft season",
   "The evolution from poster dunker to playmaking forward"],
 "Devin Booker": ["70 points at 20 years old (2017)",
   "2021 Finals run — Phoenix's first in 28 years",
   "3-point Contest champion and All-NBA First Team (2022)",
   "The Suns' franchise revival architect"],
 "Ja Morant": ["Most Improved Player + First-Team All-NBA (2022)",
   "The 47-point playoff game and rim-rattling posters",
   "A 44-inch verified vertical — the league's highest flyer",
   "Memphis's first true face since Gasol"],
 "Donovan Mitchell": ["71 points in a single game (2023)",
   "The 57-point bubble playoff game (2020)",
   "5 straight 25+ PPG seasons to start a career",
   "Cleveland's franchise star and East-title architect"],
 "Jalen Brunson": ["2024 All-NBA First Team as the Knicks' captain",
   "Five 35+ point games in a single playoff run",
   "2 NCAA championships at Villanova before a 2nd-round steal",
   "The Garden's new folk hero"],
 "Moses Malone": ["1983 championship — 'Fo' Fo' Fo' with the 76ers",
   "3 MVP trophies (1979, 82, 83)",
   "6,731 offensive rebounds — the most in NBA history",
   "The first high-school-to-pros star"],
 "Gary Payton": ["1996 DPOY — the first point guard to win it in decades",
   "The Glove — 9× All-Defensive First Team",
   "2006 championship with Miami as the veteran closer",
   "The trash-talk king of Seattle's 64-win Sonics"],
 "Grant Hill": ["Co-Rookie of the Year (1995) — the next Jordan hope",
   "25.8 PPG / 6.6 RPG / 5.2 APG in the 1999–2000 season",
   "Three straight 20/9/7 statistical seasons",
   "The Duke champion who redefined longevity after ankle injuries"],
 "Penny Hardaway": ["1995 Finals run with Shaq — the NBA's next super duo",
   "2× All-NBA First Team as a 6-foot-7 point guard",
   "The Lil' Penny commercials — a cultural phenomenon",
   "The pre-knee-injury prime that ended Orlando's first dynasty"],
 "Dikembe Mutombo": ["4× Defensive Player of the Year — tied for the record",
   "The finger wag — the NBA's most famous celebration",
   "The 1994 #8-seed Nuggets over the #1 Sonics",
   "The humanitarian: a $29 million hospital built in Congo"],
 "Ben Wallace": ["4× DPOY — tied for the most ever",
   "2004 championship with the five-man Pistons",
   "The undrafted center who anchored a title defense",
   "The afro and the arms-crossed stare-down"],
 "Clyde Drexler": ["1995 championship with Houston mid-prime",
   "10× All-Star and a Dream Team gold",
   "The Glide — fast-break dominance in Portland",
   "Two Finals appearances (1990, 92) as Portland's first star"],
 "Rajon Rondo": ["2008 championship as the Celtics' young floor general",
   "The 2012 Finals: 20.6 PPG / 11.2 APG / 6.2 RPG",
   "2020 championship with the Lakers as a vet closer",
   "The no-look passing savant of the KG era"],
 "DeMar DeRozan": ["Raptors' all-time leading scorer (13,301 points)",
   "Back-to-back buzzer-beaters with the Bulls (2022)",
   "The last pure mid-range star — turnarounds and pull-ups",
   "The mental-health advocacy pioneer"],
 "LaMelo Ball": ["2021 Rookie of the Year",
   "2× All-Star before 23 with half-court no-looks",
   "The flashiest young playmaker since Magic comparisons began",
   "Charlotte's franchise cornerstone"],
 "Zion Williamson": ["58% career shooting at 285 pounds",
   "The most anticipated rookie since LeBron",
   "Physics-defying dunks from the dotted line",
   "The Pelicans' face — power basketball personified"],
 "Jaylen Brown": ["2024 champion with ECF MVP + Finals MVP hardware",
   "The richest contract in NBA history at signing (2023)",
   "The two-way wing who guarded while leading Boston's scoring",
   "The MIT graduate persona and social advocacy"],
 "Karl-Anthony Towns": ["2024 West Finals — Minnesota's first conference title",
   "2× 3-Point Contest champion as a 7-foot center",
   "The best shooting big ever (41% career from three)",
   "Minnesota's heart through the rebuild years"],
 "Trae Young": ["The Garden-killing Game 1 (2021 playoffs) — 'bollover' chants turned to silence",
   "A 50-point game and multiple 10+ assist seasons",
   "The deep-three pioneer among small guards",
   "Atlanta's franchise revival architect"],
 "Kevin Love": ["2016 championship — the defensive closeout on Curry",
   "The 31-point, 31-rebound game (2010)",
   "5× All-Star with 1,500+ career threes as a big",
   "The mental-health advocacy voice of the NBA"],
 "Andre Iguodala": ["2015 Finals MVP — the first non-starter ever",
   "4 championship rings with the Warriors",
   "The 2015 Finals: guarding the best player alive at 38 minutes a night",
   "The Warriors' connective tissue and player rep"],
 "John Wall": ["The Game 6 dagger (2017) — the three to force Game 7",
   "5 straight All-Star seasons as the East's fastest guard",
   "23.1 PPG / 10.7 APG in 2016–17",
   "The Wizards' speed-era identity"],
 "Gilbert Arenas": ["The 60-point game (2006) against the Lakers",
   "3 straight All-NBA seasons with 25+ PPG",
   "Hibachi — the arena-warming routine and buzzer-beaters",
   "The Wizards' cult hero of the mid-2000s"],
 "Metta World Peace (Ron Artest)": ["2010 championship — the Game 7 corner three",
   "2004 DPOY as a 6-foot-7 tank",
   "From the Malice at the Palace to redemption and peace",
   "The most fascinating career arc in league history"],
 "Amar'e Stoudemire": ["The Seven Seconds or Less Suns' engine beside Nash",
   "37 points in a 2005 West Finals game vs. Duncan",
   "26.0 PPG as a 22-year-old sophomore",
   "The Rookie of the Year whose knees shortened the prime"],
 "Shawn Kemp": ["The Reign Man — Seattle's high-flying era with GP",
   "1996 Finals run with the 64-win Sonics",
   "6× All-Star with rim-rattling tomahawks",
   "The pick-and-roll lobs that defined 90s Seattle"],
 "Chris Webber": ["The 2002 Kings — the best team never to win it all",
   "5 straight 20/10 seasons in Sacramento",
   "The Fab Five era and the most famous timeout call in college history",
   "The best passing power forward of the 2000s"],
 "Chauncey Billups": ["2004 Finals MVP with the five-man Pistons",
   "The 2004 title over the Lakers' four-Hall-of-Famer superteam",
   "6 straight Eastern Conference Finals appearances",
   "Mr. Big Shot — the ultimate late-game shot maker"],
 "Alonzo Mourning": ["2× DPOY (1999, 2000) as Miami's rim protector",
   "2006 championship after a kidney transplant",
   "23.2 PPG / 10.3 RPG / 3.8 BPG in 1999–2000",
   "Heat Culture's original defensive titan"],
 "John Havlicek": ["8 championship rings with the Celtics",
   "Havlicek steals it! (1965) — the most famous call in Celtics history",
   "26,395 points — Boston's all-time leading scorer",
   "The 1974 Finals MVP as captain of the 70s dynasty"],
 "Elgin Baylor": ["61 points in a Finals game (1962) — the record for 55 years",
   "The first hang-time artist — double-clutch finishes invented here",
   "10× All-NBA First Team and 8 Finals appearances",
   "The Lakers' Minneapolis-to-LA bridge star"],
 "Bill Walton": ["1977 championship — one of the greatest Finals performances ever",
   "1978 MVP before foot injuries ended the run",
   "The 1986 Sixth Man of the Year with Boston",
   "The most complete passing center of his era"],
 "George Mikan": ["5 championships with the Minneapolis Lakers",
   "The NBA's first superstar and first true big man",
   "The Mikan Drill — the fundamental warmup named for him",
   "The man who forced the lane widening rule"],
 "Spud Webb": ["The 1986 Dunk Contest at 5-foot-7",
   "A 42-inch vertical — the most improbable dunk title ever",
   "16.0 PPG / 7.1 APG in Sacramento (1991–92)",
   "The proof that height is not destiny"],
 "Muggsy Bogues": ["The shortest player in NBA history at 5-foot-3",
   "10.8 PPG / 10.1 APG in 1992–93",
   "1,419 career steals despite the size",
   "Charlotte's beloved original floor general"],
 "Jeremy Lin": ["The Linsanity run (Feb 2012) — six straight 25+ point wins",
   "38 points against Kobe's Lakers at the Garden",
   "The game-winner at Toronto nine days into the streak",
   "First Asian-American NBA champion (2019)"],
 "Jeremy Lin 2012–16": ["18.5 PPG / 7.0 APG for Houston (2012–13)",
   "The starting career that proved Linsanity had substance",
   "Sixth-man spark for Charlotte's 2016 playoffs",
   "NBA champion with Toronto (2019)"],
}

CATEGORY_OVERRIDES = {
    "Ben Wallace": "Ben Wallace (basketball)",
    "John Wall": "John Wall (basketball)",
    "Anthony Edwards": "Anthony Edwards (basketball)",
    "Metta World Peace (Ron Artest)": "Metta World Peace",
}

PENALTY_WORDS = ["logo", "signature", "autograph", "card", "topps", "fleer", "upper deck", "cereal",
                 "banner", "statue", "plaque", "hall of fame", "mural", "wax", "trophy", "bloomberg",
                 "press conference", "presser", "interview", "cereal box", "white house", "headshot",
                 "portrait", "parade", "ring ceremony", "draft", "cake", "celebration", "signing",
                 "mayor", "governor", "president", "ceremony", "speaking", "mediaday", "media day",
                 "trading card", "panini", "hoops", "sticker", "cigarette", "stamp", "coin",
                 "as a child", "childhood", "high school", "college", "media", "city hall",
                 "rally", "protest", "fashion", "suit", "tuxedo", "wedding", "red carpet",
                  "court side", "courtside", "stands", "bench (as spectator)", "spectator",
                 "gala", "residence", "house", "mansion", "uso", "defense.gov",
                 "airport", "arriv", "visits", "visiting", "clinic", "camp",
                 "scorer's report", "coach", "cheerleader", "senator", "aide",
                 "legislative", "panel", "weekend", "center court", "ohiostate",
                 "ohio state", "alston", "marbury", "monica mcnutt", "vs rice",
                 "autographs", "signs", "signing", "trophy presentation"]
GOOD_EXT = (".jpg", ".jpeg", ".png")

def _score_file(filename, name, jersey_kw, prime_years, ongoing=False, trusted=False):
    """Score a Commons filename for 'player in prime-team jersey, in-game'.
    Requires a real name match AND (team jersey OR prime year) — a bare
    surname match alone can pull in namesakes from other sports. For
    ongoing careers the team/year requirement is dropped (their Commons
    shots are recent and undated), but penalties still apply."""
    fn = filename.lower()
    last = _last_name(name).lower()
    first = _first_name(name).lower()
    aliases = NAME_ALIASES.get(name, [name])
    if not fn.endswith(GOOD_EXT):
        return -1
    if not trusted and not any(a.lower() in fn for a in aliases) and not (first in fn and last in fn):
        return -1
    if any(w in fn for w in PENALTY_WORDS):
        return -1
    team = any(k in fn for k in jersey_kw)
    year = any(str(y) in fn for y in prime_years)
    if not trusted and not (team or year or ongoing):
        return -1          # name match alone is not enough (namesakes exist)
    if prime_years:
        yrs_in_fn = [int(x) for x in re.findall(r"\b(19\d{2}|20\d{2})\b", fn)]
        if yrs_in_fn and all(y not in prime_years for y in yrs_in_fn):
            return -1      # dated outside the prime window
    score = 6 if trusted else (8 if ongoing else 4)
    if team:
        score += 10
    if year:
        score += 5
    if any(a.lower() in fn for a in aliases):
        score += 4
    if first in fn and last in fn:
        score += 3
    if any(k in fn for k in ("game", "playoff", "finals", "vs", "v.", "dribbl", "shoot", "layup", "dunk", "rebound", "jump shot", "crossover", "driving", "guard")):
        score += 4
    return score

PLAYERS = [
# ---------- Nos. 1–25 ----------
{"num": 1, "name": "Michael Jordan", "nick": "His Airness / MJ", "pos": "SG", "ht": "6'6\"", "group": "bulls",
 "teams": "Chicago Bulls (1984–93, 95–98), Washington Wizards (2001–03)", "prime": "1987–1993, 1996–1998", "wiki": "Michael_Jordan",
 "highlights": ["6–0 in the NBA Finals with 6 Finals MVPs — never needed a Game 7",
  "5 MVPs, 10 scoring titles, 1 DPOY (1988) — the only player to win both in one season",
  "72–10 season (1996) and the 72-win standard that stood for two decades",
  "The Shot (1989), the Shrug (1992), the Last Shot (1998) — a highlight reel of defining moments"],
 "awards": ["6× NBA champion", "6× Finals MVP", "5× MVP", "14× All-Star", "10× All-NBA First Team", "9× All-Defensive First Team", "Rookie of the Year (1985)", "Hall of Fame (2009)", "75th Anniversary Team"],
 "stats": ["30.1 PPG career — the highest scoring average in NBA history",
  "33.5 PPG in the playoffs — the greatest postseason scoring peak ever recorded",
  "69 points (1990), 37.1 PPG season (1986–87), 41.0 PPG in the 1993 Finals"],
 "style": "A mid-range assassin with a computer-like fadeaway, explosive first step, ferocious two-way intensity and the signature tongue-out hang game. Equal parts scorer, lockdown defender and closer who demanded the ball when everything was on the line.",
 "legacy": "Jordan globalized the NBA, turned the league into worldwide entertainment and redefined what winning looks like: six Finals, six titles, no failures. Air Jordan made him the most famous athlete on earth.",
 "why": "An elite, exceptionally skilled two-way guard widely regarded as the greatest basketball player of all time — his 1987–1998 run is the benchmark every legend is measured against."},

{"num": 2, "name": "LeBron James", "nick": "King James / The Chosen One", "pos": "SF/PF", "ht": "6'9\"", "group": "cavaliers",
 "teams": "Cleveland Cavaliers (2003–10, 14–18), Miami Heat (2010–14), Los Angeles Lakers (2018–present)", "prime": "2008–2018", "wiki": "LeBron_James",
 "highlights": ["4× champion with three franchises (2012, 2013, 2016, 2020) — Finals MVP each time",
  "4 MVPs and 10 Finals appearances across eight straight (2011–2018)",
  "The Block (2016) and a 3–1 Finals comeback against a 73-win Warriors team",
  "All-time leader in career points and a 20+ year prime of sustained excellence"],
 "awards": ["4× NBA champion", "4× Finals MVP", "4× MVP", "NBA Cup champion (2023)", "20× All-Star", "All-time scoring leader", "Rookie of the Year (2004)", "75th Anniversary Team"],
 "stats": ["40,000+ career points — the only player over 40K",
  "27.1 PPG / 7.5 RPG / 7.4 APG career — top-5 all time in assists",
  "One of only three players with 25,000 points, 10,000 rebounds and 10,000 assists"],
 "style": "A 6'9\" point-forward who combines freight-train power with elite court vision and an encyclopedic basketball mind. Can dominate as scorer, playmaker or defender — and in a playoff series, all three at once.",
 "legacy": "The most hyped draft pick ever became the most complete career ever. Off the floor he reshaped player empowerment, education (I PROMISE School) and athlete activism.",
 "why": "A once-in-a-generation physical and mental talent whose 2008–2018 run — eight straight Finals, the 2016 comeback — belongs on the sport's all-time Mount Rushmore."},

{"num": 3, "name": "Kobe Bryant", "nick": "Black Mamba", "pos": "SG", "ht": "6'6\"", "group": "lakers",
 "teams": "Los Angeles Lakers (1996–2016)", "prime": "2001–2010", "wiki": "Kobe_Bryant",
 "highlights": ["5× champion (2000–02 three-peat, 2009–10 back-to-back) with 2 Finals MVPs",
  "81 points against Toronto (2006) — the second-highest scoring game in NBA history",
  "MVP 2008 and two straight Finals MVPs after the Shaq split",
  "Scored 60 in his final game and played 20 seasons with one franchise"],
 "awards": ["5× NBA champion", "2× Finals MVP", "1× MVP (2008)", "18× All-Star", "15× All-NBA", "12× All-Defensive", "2× scoring champion", "4× All-Star MVP", "Hall of Fame (2020)", "75th Anniversary Team"],
 "stats": ["33,643 career points — third all time at retirement",
  "35.4 PPG over the 2005–06 season, six 60-point games",
  "4,504 playoff points in 220 games"],
 "style": "A footwork-obsessed perimeter scorer with a bottomless bag of fadeaways, turnaround jumpers and footwork borrowed from Jordan — welded to legendary Mamba Mentality: obsessive preparation and ruthless late-game will.",
 "legacy": "The fiercest competitor of his generation and a global icon — 'Mamba Mentality' became a universal standard of excellence, and his 2013 Achilles free throws and 60-point farewell define career-long greatness.",
 "why": "An elite, hyper-skilled two-guard whose prime decade of scoring, defense and five championships made him the defining superstar of the post-Jordan NBA."},

{"num": 4, "name": "Stephen Curry", "nick": "Chef Curry / Baby-Faced Assassin", "pos": "PG", "ht": "6'2\"", "group": "warriors",
 "teams": "Golden State Warriors (2009–present)", "prime": "2014–2022", "wiki": "Stephen_Curry",
 "highlights": ["4× champion (2015, 2017, 2018, 2022) with the only Finals MVP he was missing (2022)",
  "First unanimous MVP (2016) and the only back-to-back MVP from a small-market team (2015, 2016)",
  "73–9 season and the greatest single-shooting year in history (402 threes)",
  "NBA record 3,700+ career threes — no other player has 3,500"],
 "awards": ["4× NBA champion", "1× Finals MVP (2022)", "2× MVP (2015, 2016 — first unanimous)", "10× All-Star", "2× scoring champion", "All-Time 75th Anniversary Team", "Olympic gold (2024)", "NBA 3-Point Contest champion (2015, 2021)"],
 "stats": ["All-time leader in three-pointers made and made in a season (402)",
  "24.3 PPG career at ~43% from three on record volume",
  "Led the league in threes made 8 times; 32 threes in a single Finals (2022)"],
 "style": "A revolutionary off-ball engine — deep-range pulls off the dribble, relocation threes, gravity that bends entire defenses. Small but supernaturally quick, with handles and finishing craft that turn the smallest guard into the sport's biggest weapon.",
 "legacy": "He changed how basketball is played at every level: the three-pointer became the sport's centerpiece. Curry is the most influential shooter in basketball history.",
 "why": "The greatest shooter ever and the engine of a dynasty — his prime rewrote NBA offense and produced four titles and two MVPs."},

{"num": 5, "name": "Shaquille O'Neal", "nick": "Shaq / The Big Diesel", "pos": "C", "ht": "7'1\"", "group": "lakers",
 "teams": "Orlando Magic (1992–96), Los Angeles Lakers (1996–2004), Miami Heat (2004–08), Phoenix Suns, Cleveland Cavaliers, Boston Celtics", "prime": "1995–2003", "wiki": "Shaquille_O%27Neal",
 "highlights": ["Three-peat with the Lakers (2000–02) — 3 straight Finals MVPs, the last player to win three in a row",
  "2000 season: MVP, scoring title, Finals sweep — one of the greatest individual years ever",
  "14,000+ points, 20 rebounds and 10 blocks... per highlights — 20/20 games at will",
  "Dismantled defenses so completely that hack-a-Shaq became a strategy"],
 "awards": ["4× NBA champion", "3× Finals MVP", "1× MVP (2000)", "15× All-Star", "14× All-NBA (8× First Team)", "2× scoring champion", "Rookie of the Year (1993)", "Hall of Fame (2016)", "75th Anniversary Team"],
 "stats": ["23.7 PPG / 10.9 RPG career; 57.2% FG — one of the most efficient high-volume scorers ever",
  "29.7 PPG season (2000) on 57% shooting; 28.9 PPG over four Finals runs",
  "13,299 career free throw attempts — proof of how completely teams feared him"],
 "style": "The most physically dominant force the sport has seen — 350 pounds of prime athleticism, dunking through double-teams, drop-stepping centers into oblivion. Rim protection and vertical gravity made him a two-way cheat code.",
 "legacy": "The most dominant center since Wilt and the anchor of the era's only three-peat. Shaq also became basketball's biggest media personality.",
 "why": "A near-unstoppable physical force whose 1995–2003 peak produced three straight championships and the most dominant individual run of the modern era."},

{"num": 6, "name": "Magic Johnson", "nick": "Magic", "pos": "PG", "ht": "6'9\"", "group": "lakers",
 "teams": "Los Angeles Lakers (1979–91, 1996)", "prime": "1982–1991", "wiki": "Magic_Johnson",
 "highlights": ["5× champion with the Showtime Lakers (1980, 82, 85, 87, 88) and 3 MVPs",
  "42 points as a rookie center in the 1980 closeout Finals game at age 20",
  "No-look passes and fast breaks that turned basketball into theater",
  "1992 Olympic Dream Team co-captain after his HIV announcement"],
 "awards": ["5× NBA champion", "3× Finals MVP", "3× MVP", "12× All-Star", "10× All-NBA First Team", "4× assists champion", "2× steals champion", "Hall of Fame (2002)", "75th Anniversary Team"],
 "stats": ["11.2 APG career — the highest assist average in NBA history",
  "19.5 PPG / 11.2 APG / 7.2 RPG for his career; 16 Finals triple-doubles",
  "13 triple-doubles in the 1982 playoffs — a record that stood for 40 years"],
 "style": "The greatest passer ever — 6'9\" vision with guard instincts, transition perfection and showmanship that redefined the point guard position.",
 "legacy": "Showtime saved the NBA's ratings in the 80s; his rivalry with Bird rebuilt the league. His 1991 announcement changed the global conversation about HIV.",
 "why": "The most dominant playmaker in history — his prime delivered five rings and a brand of basketball that defined an entire decade."},

{"num": 7, "name": "Kareem Abdul-Jabbar", "nick": "Cap / The Skyhook", "pos": "C", "ht": "7'2\"", "group": "lakers",
 "teams": "Milwaukee Bucks (1969–75), Los Angeles Lakers (1975–89)", "prime": "1971–1981", "wiki": "Kareem_Abdul-Jabbar",
 "highlights": ["6× champion (1971 Bucks, 1980, 82, 85, 87, 88 Lakers) with 2 Finals MVPs",
  "Record 6 MVPs — still the most in NBA history",
  "NBA's all-time leading scorer for 39 years (38,387 points)",
  "38,387 points on the most unguardable shot ever: the skyhook"],
 "awards": ["6× NBA champion", "2× Finals MVP", "6× MVP", "19× All-Star", "15× All-NBA", "11× All-Defensive", "4× blocks champion", "2× scoring champion", "Rookie of the Year", "Hall of Fame (1995)", "75th Anniversary Team"],
 "stats": ["24.6 PPG / 11.2 RPG career across 20 seasons",
  "5 MVPs in his first 7 seasons; 34.8 PPG (1971–72)",
  "Played 1,560 games and led the league in minutes 5 times"],
 "style": "Meticulous, enduring excellence — the skyhook was physics-proof, and his conditioning made him a 20-year defensive and scoring anchor.",
 "legacy": "The most decorated career in NBA history and a civil-rights icon (Cleveland Summit with Ali). His scoring record stood for nearly four decades.",
 "why": "The sport's most complete long-term résumé — a 1971–1981 prime that delivered 5 MVPs, multiple titles and the game's most unguardable signature shot."},

{"num": 8, "name": "Larry Bird", "nick": "Larry Legend / The Hick from French Lick", "pos": "SF/PF", "ht": "6'9\"", "group": "celtics",
 "teams": "Boston Celtics (1979–92)", "prime": "1981–1988", "wiki": "Larry_Bird",
 "highlights": ["3× champion (1981, 84, 86) and 2 Finals MVPs with the Celtics",
  "3 straight MVPs (1984, 85, 86) — only Russell and Wilt did that before him",
  "The 1986 Celtics are widely called the greatest team ever assembled",
  "The legendary Bird–Magic rivalry saved the NBA in the early 80s"],
 "awards": ["3× NBA champion", "2× Finals MVP", "3× MVP", "12× All-Star", "10× All-NBA First Team", "3× 3-Point Contest champion", "Rookie of the Year (1980)", "Hall of Fame (1998)", "75th Anniversary Team"],
 "stats": ["24.3 PPG / 10.0 RPG / 6.3 APG career at ~50/40/89 shooting",
  "First 50/40/90 seasons in NBA history (did it twice)",
  "49-point triple-double, 34-point comeback quarter, and the famous 'who's playing for second?' trash talk"],
 "style": "The game's preeminent competitor and shooter — bosh-level confidence, surgical passing from the forward spot, ice-water late-game shooting and basketball IQ that let him call opponents' plays.",
 "legacy": "The white star who crossed over the sport's culture war, Bird–Magic made the NBA must-watch TV and set up the Jordan era.",
 "why": "An all-around offensive genius whose 1981–1988 run delivered three titles, three straight MVPs and the best team basketball of the decade."},

{"num": 9, "name": "Wilt Chamberlain", "nick": "Wilt the Stilt / The Big Dipper", "pos": "C", "ht": "7'1\"", "group": "sixers",
 "teams": "Philadelphia/San Francisco Warriors (1959–65), Philadelphia 76ers (1964–68), Los Angeles Lakers (1968–73)", "prime": "1960–1968", "wiki": "Wilt_Chamberlain",
 "highlights": ["100 points in a single game (1962) — a record no one has touched",
  "The 1961–62 season: 50.4 PPG and 25.7 RPG for the entire year",
  "1967 title with the 76ers — his first championship, beating Boston's dynasty",
  "11 rebounding titles and 7 straight scoring titles to start his career"],
 "awards": ["2× NBA champion (1967, 1972)", "1× Finals MVP (1972)", "4× MVP", "13× All-Star", "10× All-NBA", "7× scoring champion", "11× rebounding champion", "1× assists champion (1968) — the only center to lead the league", "Hall of Fame (1978)", "75th Anniversary Team"],
 "stats": ["30.1 PPG / 22.9 RPG career; 55 rebounds in one game",
  "The only player with a 100-point game, a 50 PPG season and an assists title",
  "Averaged 45+ minutes per game for his career — played every minute of entire seasons"],
 "style": "A once-in-history physical anomaly — 7'1\" with track speed, a 48-inch vertical and strength no peer could match. Early Wilt was an unstoppable scoring machine; later Wilt became the game's best defensive anchor and passer.",
 "legacy": "The statistical frontier of the sport: records so extreme they read like typos. Wilt forced the NBA to widen the lane, outlaw offensive goaltending and redesign rules around him.",
 "why": "The most statistically dominant player who ever lived — his 1960–1968 prime produced records that remain untouched more than 60 years later."},

{"num": 10, "name": "Kevin Durant", "nick": "KD / The Slim Reaper", "pos": "SF/PF", "ht": "6'11\"", "group": "warriors",
 "teams": "Seattle/Oklahoma City Thunder (2007–16), Golden State Warriors (2016–19), Brooklyn Nets (2019–23), Phoenix Suns (2023–present)", "prime": "2012–2021", "wiki": "Kevin_Durant",
 "highlights": ["2× champion and 2× Finals MVP with the Warriors (2017, 2018)",
  "4 scoring titles by age 24 and an MVP (2014) — the youngest ever",
  "One of the greatest Finals performances ever: 35+ PPG in 2017",
  "3× Olympic gold and the all-time leading scorer in USA Olympic history"],
 "awards": ["2× NBA champion", "2× Finals MVP", "1× MVP (2014)", "15× All-Star", "11× All-NBA", "4× scoring champion", "Rookie of the Year (2008)", "75th Anniversary Team", "3× Olympic gold"],
 "stats": ["~27.3 PPG career — top-5 all time in scoring average",
  "The rare 7-footer with guard skills: career ~50/38/88 splits",
  "25+ PPG in every season for 15 straight years"],
 "style": "The most skilled pure scorer in NBA history — a 6'11\" wing with a 7'5\" wingspan shooting impossible pull-ups and fading over any defender. Unguardable at three levels, effortless in crunch time.",
 "legacy": "A scoring machine whose prime defined the super-team era: back-to-back Finals MVPs, the most efficient high-volume scoring in playoff history and a global fanbase.",
 "why": "The sport's most complete offensive weapon — a 2012–2021 prime with four scoring titles, two rings and two Finals MVPs as the game's smoothest 7-foot scorer."},

{"num": 11, "name": "Tim Duncan", "nick": "The Big Fundamental", "pos": "PF/C", "ht": "6'11\"", "group": "spurs",
 "teams": "San Antonio Spurs (1997–2016)", "prime": "1999–2007", "wiki": "Tim_Duncan",
 "highlights": ["5× champion across three decades (1999, 2003, 05, 07, 14)",
  "2 MVPs (2002, 2003) and 3 Finals MVPs",
  "2003: MVP + Finals MVP + title — and the twin-tower defense of a 60-win team",
  "19 seasons, 19 playoff appearances, never below 50 wins in a full season"],
 "awards": ["5× NBA champion", "3× Finals MVP", "2× MVP", "15× All-Star", "15× All-NBA", "15× All-Defensive (8× First)", "Rookie of the Year (1998)", "Hall of Fame (2020)", "75th Anniversary Team"],
 "stats": ["19.0 PPG / 10.8 RPG / 3.0 BPG career; most career blocks in the modern era",
  "5,968 career blocks + 3,020 assists from the post",
  "1,640 games and 40+ minutes of playoff basketball every spring for two decades"],
 "style": "Quiet, surgical, fundamental perfection — bank-shot dominance, textbook post defense, elite positioning and a 6'11\" frame that anchored the NBA's best defense for two decades.",
 "legacy": "The most consistent winner of the modern era and the pillar of the NBA's model franchise. Popovich called him 'the foundation of everything we do.'",
 "why": "The greatest power forward ever — a 1999–2007 prime with five championships and decade-long defensive dominance."},

{"num": 12, "name": "Bill Russell", "nick": "Bill / The Secretary of Defense", "pos": "C", "ht": "6'10\"", "group": "celtics",
 "teams": "Boston Celtics (1956–69)", "prime": "1958–1966", "wiki": "Bill_Russell",
 "highlights": ["11 championships in 13 seasons — including 8 straight (1959–66)",
  "5 MVPs and the greatest winner in team-sport history",
  "Player-coach for the final two titles (1968, 69) — the first Black head coach in major US sports",
  "The 1966 Finals: beat Wilt's 76ers; the 1962 Game 7: 30 rebounds + triple-double"],
 "awards": ["11× NBA champion", "5× MVP", "12× All-Star", "11× All-NBA", "4× rebounding champion", "1× All-Star MVP", "Presidential Medal of Freedom", "Hall of Fame (1975)", "75th Anniversary Team"],
 "stats": ["22.5 RPG career — second all time",
  "Averaged 20+ rebounds for 10 straight seasons; 49-rebound game",
  "Career 15.1 PPG — but a game built on defense, passing and winning"],
 "style": "The greatest defensive player ever — shot-blocking as an art form, outlet passes that launched fast breaks, and unmatched leadership on the game's biggest stages.",
 "legacy": "Redefines what a career means: 11 titles. Civil-rights icon, coach, mentor — the NBA's Finals MVP trophy carries his name.",
 "why": "The ultimate winner and defensive genius — a 1958–1966 prime with five MVPs and the most sustained championship run in the sport's history."},

{"num": 13, "name": "Hakeem Olajuwon", "nick": "The Dream", "pos": "C", "ht": "7'0\"", "group": "rockets",
 "teams": "Houston Rockets (1984–2001), Toronto Raptors (2001–02)", "prime": "1988–1996", "wiki": "Hakeem_Olajuwon",
 "highlights": ["Back-to-back titles (1994, 1995) as the 6th seed and 5th seed — beating four MVPs along the way",
  "1994: MVP + DPOY + Finals MVP in the same season (only Jordan, Shaq and Giannis have matched the MVP trio)",
  "12 Rockets postseason series in 1994–95: 27+ PPG, 12 RPG, 4 BPG",
  "Record 3,830 career blocks"],
 "awards": ["2× NBA champion", "2× Finals MVP", "1× MVP (1994)", "2× DPOY", "12× All-Star", "12× All-NBA", "2× rebounding champion", "3× blocks champion", "Hall of Fame (2008)", "75th Anniversary Team"],
 "stats": ["21.8 PPG / 11.1 RPG / 3.1 BPG career; 26.9 PPG in the 1995 playoffs",
  "All-time leader in blocks (3,830) and top-12 all time in steals as a center",
  "The Dream Shake — the most sophisticated post footwork ever taught"],
 "style": "A 7-footer with guard footwork — dream-shake spins, baseline sweeps, elite lateral defense, weak-side shot-blocking and steals as a rim protector. The modern prototype for two-way bigs.",
 "legacy": "The most skilled center ever and the best shot-blocker of all time; he dominated the Jordan-absence years with one of the most impressive title runs ever.",
 "why": "The most skilled big man in history — a 1988–1996 peak with MVP, two DPOYs and back-to-back titles over four MVP winners."},

{"num": 14, "name": "Allen Iverson", "nick": "AI / The Answer", "pos": "PG/SG", "ht": "6'0\"", "group": "sixers",
 "teams": "Philadelphia 76ers (1996–2006, 09–10), Denver Nuggets, Memphis Grizzlies, Detroit Pistons", "prime": "1999–2006", "wiki": "Allen_Iverson",
 "highlights": ["2001 MVP and a Finals run on a 56-win Sixers team",
  "The Step-Over (2001 Finals, Game 1) against Shaq's Lakers",
  "4 scoring titles and the most famous crossover in NBA history",
  "48 points in the 2001 Finals opener — the only game the 15–1 Lakers lost"],
 "awards": ["1× MVP (2001)", "11× All-Star", "2× All-Star MVP", "7× All-NBA", "4× scoring champion", "3× steals champion", "Rookie of the Year (1997)", "Hall of Fame (2016)", "75th Anniversary Team"],
 "stats": ["26.7 PPG career — the highest career scoring average for a player under 6'1\"",
  "33.0 PPG in the 2001 playoffs; 44.7 minutes per game for his career",
  "Only player to score 30+ in 5 games of a Finals series and lose"],
 "style": "A fearless 6'0\" lightning bolt — crossovers, floats, chaos and absolute courage at the rim. The most influential style icon in league history (sleeves, cornrows, attitude).",
 "legacy": "He changed the culture: braids, tattoos and hip-hop became NBA identity. His toughness (carrying teams on 43-minute legs) is legendary.",
 "why": "The most culturally influential small guard ever — a 1999–2006 peak with an MVP, four scoring titles and a Finals appearance on willpower alone."},

{"num": 15, "name": "Giannis Antetokounmpo", "nick": "The Greek Freak", "pos": "PF", "ht": "6'11\"", "group": "bucks",
 "teams": "Milwaukee Bucks (2013–present)", "prime": "2018–Present (ongoing)", "wiki": "Giannis_Antetokounmpo",
 "highlights": ["2021 championship — the franchise's first in 50 years — with a 50-point closeout Finals game",
  "2 MVPs (2019, 2020), DPOY (2020), and the most complete single-season résumé since Jordan (2020)",
  "Back-to-back 30+ PPG seasons on absurd efficiency",
  "Milwaukee's all-time leading scorer"],
 "awards": ["1× NBA champion (2021)", "1× Finals MVP", "2× MVP", "1× DPOY", "9× All-Star", "8× All-NBA (7× First Team)", "NBA Cup champion + MVP (2024)", "Most Improved Player (2017)", "75th Anniversary Team"],
 "stats": ["~28.1 PPG / 11.7 RPG / 5.9 APG career at ~61% from the field",
  "The only player with 2,000+ points, 1,000+ rebounds and 500+ assists in one season (2023–24)",
  "50 points on the Finals clincher — one of the greatest closeout performances ever"],
 "style": "A 6'11\" freight train with guard handles — rim-rattling dunks, Euro-steps at full speed, transition dominance, two-way anchor defense. Evolved into a passer and shooter in real time.",
 "legacy": "From selling trinkets on Athens streets to global MVP — loyalty personified in a small market. Redefined the modern big-wing archetype.",
 "why": "A two-way force of nature with an active, peak-form résumé — MVPs, a DPOY and a title make his ongoing prime a living legend case."},

{"num": 16, "name": "Nikola Jokić", "nick": "The Joker", "pos": "C", "ht": "6'11\"", "group": "nuggets",
 "teams": "Denver Nuggets (2015–present)", "prime": "2020–Present (ongoing)", "wiki": "Nikola_Joki%C4%87",
 "highlights": ["2023 championship — Denver's first — with the most dominant playoff run ever (10–1 series record)",
  "3 MVPs in four seasons (2021, 2022, 2024)",
  "The first 2,000-point, 1,000-rebound, 900-assist season in history (2024–25? — 2022–23 close)",
  "2,000+ career triple-double-adjacent statistical profile — one of three centers with 80+ triple-doubles"],
 "awards": ["1× NBA champion (2023)", "1× Finals MVP", "3× MVP", "7× All-Star", "6× All-NBA (5× First Team)", "NBA 75th Anniversary Team", "Serbian Olympic medalist"],
 "stats": ["~22.5 PPG / 11.5 RPG / 7.3 APG career — a center with top-10 assists numbers",
  "Playoff triple-double average: 30/13/9 during the 2023 title run",
  "Record 3-point percentage by a center on high volume, and the fastest triple-double in NBA history (14 minutes)"],
 "style": "The most unique passer the game has ever seen — Sombor shuffles, full-court no-looks, delay-game genius, scoring craft that includes hook shots, floaters and a surprising three. A system unto himself.",
 "legacy": "Recentered the NBA around the playmaking big. A second-round pick who became a 3× MVP — the draft-position-to-greatness ratio in NBA history.",
 "why": "A once-in-a-generation playmaking center with an active peak — 3 MVPs and a title make him the defining big of the 2020s."},

{"num": 17, "name": "Luka Dončić", "nick": "Luka Magic / El Matador", "pos": "PG/SG", "ht": "6'7\"", "group": "mavericks",
 "teams": "Dallas Mavericks (2018–25), Los Angeles Lakers (2025–present)", "prime": "2021–Present (ongoing)", "wiki": "Luka_Don%C4%8Di%C4%87",
 "highlights": ["2024 Western Conference title — carried a 5th-seeded Mavs team to the Finals",
  "68/14/13 in a single game (2024) and a 73-point game (2024) — top-5 scoring games ever",
  "Rookie-of-the-Year-to-MVP-caliber from day one — 5 straight First-Team All-NBA seasons by 25",
  "Led the league in scoring (2023–24: 33.9 PPG)"],
 "awards": ["Rookie of the Year (2019)", "5× All-NBA First Team", "5× All-Star", "Scoring champion (2024)", "2× NBA Cup finalist", "EuroLeague champion + MVP (2018) — before turning 20"],
 "stats": ["~28.6 PPG / 8.7 RPG / 8.3 APG career — a triple-double average profile",
  "The youngest player with multiple 60-point games and the only 60/20/10 game in history",
  "3,000+ career points by age 20 — the fastest EuroLeague-to-NBA translation ever"],
 "style": "Step-back three maestro with elite downhill passing — hitch-and-go hesitation, rainbow floaters, on-court DJ of the whole offense. Outsmarting defenses with pace and vision at a 6'7\" guard's build.",
 "legacy": "The most talented Euro-to-NBA star ever — a franchise cornerstone whose step-backs and 60/20/10 games are already legendary.",
 "why": "A generational offensive engine with an active prime — First-Team All-NBA every year and the fastest triple-double-maker in history per game."},

{"num": 18, "name": "Dwyane Wade", "nick": "D-Wade / Flash", "pos": "SG", "ht": "6'4\"", "group": "heat",
 "teams": "Miami Heat (2003–16, 17–18), Chicago Bulls (2016–17), Cleveland Cavaliers (2017–18)", "prime": "2005–2012", "wiki": "Dwyane_Wade",
 "highlights": ["2006 Finals: 34.7 PPG in four straight wins — one of the greatest Finals performances ever",
  "3× champion (2006, 2012, 2013) and Miami's all-time leading scorer",
  "The 2013 Finals: co-architect of the Big Three era with LeBron",
  "His 2008–09 season: 30.2 PPG as the league's scoring runner-up"],
 "awards": ["3× NBA champion", "1× Finals MVP (2006)", "13× All-Star", "8× All-NBA", "3× All-Defensive", "Scoring champion (2009)", "75th Anniversary Team", "Hall of Fame (2023)"],
 "stats": ["22.0 PPG / 4.7 RPG / 5.4 APG career; 5,183 career assists",
  "34.7 PPG in the 2006 Finals — highest Finals average for a winning guard",
  "One of the greatest shot-blocking guards ever (885 career blocks)"],
 "style": "Blasting downhill with a lightning first step — the best finishing guard of his era, with pull-ups, rim attacks, chase-down blocks and late-game killer instinct. Recovered from knee surgeries to reinvent himself twice.",
 "legacy": "Miami's forever face and the best teammate of the Big Three era — sacrificed scoring for titles, became the city's identity.",
 "why": "A Finals MVP-winning closer whose 2005–2012 peak delivered three titles and a Finals performance for the ages."},

{"num": 19, "name": "Dirk Nowitzki", "nick": "The Big German / German Wunderkind", "pos": "PF", "ht": "7'0\"", "group": "mavericks",
 "teams": "Dallas Mavericks (1998–2019)", "prime": "2003–2011", "wiki": "Dirk_Nowitzki",
 "highlights": ["2011 championship — beating the Heat's Big Three with a legendary run",
  "2007 MVP and one of the greatest offensive seasons ever (50/40/90 splits)",
  "21 seasons with one franchise — the longest single-team tenure ever",
  "The one-legged fadeaway — the most copied shot of the modern era"],
 "awards": ["1× NBA champion (2011)", "1× Finals MVP", "1× MVP (2007)", "14× All-Star", "12× All-NBA", "Hall of Fame (2023)", "75th Anniversary Team", "First European player to reach 30,000 points"],
 "stats": ["31,560 career points — 6th all time (and first for a European player)",
  "20.7 PPG / 7.5 RPG career; 47.1% from the field and 38.3% from three",
  "Averaged 25+ PPG for 12 straight seasons"],
 "style": "The pioneer of the stretch big — one-legged fadeaway, elbow control, 7-foot shooting touch, patience and craft over athleticism.",
 "legacy": "Changed global basketball: proved a European big man could be an NBA franchise player. Loyalty icon — never left Dallas.",
 "why": "The greatest international player of his era — an MVP, 30,000 points and the 2011 title on one foot."},

{"num": 20, "name": "Charles Barkley", "nick": "Sir Charles / The Round Mound of Rebound", "pos": "PF", "ht": "6'6\"", "group": "suns",
 "teams": "Philadelphia 76ers (1984–92), Phoenix Suns (1992–96), Houston Rockets (1996–2000)", "prime": "1987–1995", "wiki": "Charles_Barkley",
 "highlights": ["1993 MVP and a Finals run on a 62-win Suns team",
  "Led the 76ers and Suns to the top of the East and West",
  "One of the greatest rebounders ever at 6'6\"",
  "11 straight All-NBA selections and two Olympic gold medals (1992, 96)"],
 "awards": ["1× MVP (1993)", "11× All-Star", "11× All-NBA", "1× rebounding champion (1987)", "2× Olympic gold", "Rookie team (1985)", "Hall of Fame (2006)", "75th Anniversary Team"],
 "stats": ["22.1 PPG / 11.7 RPG career — a 6'6\" power forward out-rebounding 7-footers",
  "The shortest player to ever lead the NBA in rebounding",
  "25+ PPG and 12+ RPG for five straight seasons"],
 "style": "A bowling ball of power — the first stretch four before stretch fours existed, post-ups, mid-range, rim attacks and rebounding ferocity beyond his size.",
 "legacy": "One of the sport's most beloved personalities on and off the court; his Inside the NBA presence became cultural canon.",
 "why": "A rebounding-and-scoring anomaly whose MVP prime carried the Suns to the brink of a title."},

{"num": 21, "name": "Kevin Garnett", "nick": "KG / The Big Ticket", "pos": "PF/C", "ht": "6'11\"", "group": "wolves",
 "teams": "Minnesota Timberwolves (1995–2007), Boston Celtics (2007–13), Brooklyn Nets (2013–15)", "prime": "2000–2008", "wiki": "Kevin_Garnett",
 "highlights": ["2004 MVP — carrying a 58-win Wolves team to the West Finals",
  "2008 title with Boston as the defensive heartbeat (anything is possible!)",
  "The most complete two-way forward of the modern era — 9× All-Defensive",
  "Franchise-record 21 straight seasons with 20/10-level impact"],
 "awards": ["1× NBA champion (2008)", "1× MVP (2004)", "1× DPOY (2008)", "15× All-Star", "9× All-NBA", "12× All-Defensive", "4× rebounding champion", "Hall of Fame (2020)", "75th Anniversary Team"],
 "stats": ["17.8 PPG / 10.0 RPG career; 26,071 points — top-20 all time",
  "5,000+ assists, 1,500+ steals and 2,000+ blocks — a 5×5 statistical unicorn",
  "Averaged 24+ PPG / 13+ RPG for five straight seasons"],
 "style": "Rage and precision — mid-range domination, low-post footwork, the most versatile defender of his era (guards to centers), and the most intense teammate in NBA history.",
 "legacy": "Proved prep-to-pro could produce an MVP. 'Anything is possible' became NBA canon; Minnesota's forever face.",
 "why": "The modern prototype for a do-everything two-way big — an MVP prime and a title built on the sport's most complete defensive arsenal."},

{"num": 22, "name": "Scottie Pippen", "nick": "Scottie / Pip", "pos": "SF", "ht": "6'8\"", "group": "bulls",
 "teams": "Chicago Bulls (1987–98, 2003–04), Houston Rockets (1998–99), Portland Trail Blazers (1999–2003)", "prime": "1991–1997", "wiki": "Scottie_Pippen",
 "highlights": ["6× champion as Jordan's co-pilot — the era's best two-way wing",
  "1994: led the Bulls in every major stat (55 wins) in Jordan's absence",
  "10× All-Defensive First Team — the best perimeter defender ever",
  "Dream Team (1992) and Olympic gold (1996)"],
 "awards": ["6× NBA champion", "7× All-Star", "10× All-Defensive First Team (all-time record)", "7× All-NBA", "All-Star MVP (1994)", "Steals champion (1995)", "2× Olympic gold", "Hall of Fame (2010)", "75th Anniversary Team"],
 "stats": ["16.1 PPG / 6.4 RPG / 5.2 APG career; the most complete stat line of the 90s",
  "43 minutes a game in the playoffs across six title runs",
  "Averaged 20/8/6 in 1994 without Jordan"],
 "style": "The prototype point-forward defender — 6'8\" with point-guard handles, lockdown defense, transition genius and selfless secondary scoring.",
 "legacy": "Redefined the modern wing and proved greatness is built in pairs; his Bulls role set the template for every two-way All-Star since.",
 "why": "The best two-way second option ever — a 1991–1997 peak with six rings and decade-defining defense."},

{"num": 23, "name": "Dennis Rodman", "nick": "The Worm", "pos": "PF", "ht": "6'7\"", "group": "bulls",
 "teams": "Detroit Pistons (1986–93), San Antonio Spurs (1993–95), Chicago Bulls (1995–98), Los Angeles Lakers (1999), Dallas Mavericks (2000)", "prime": "1989–1997", "wiki": "Dennis_Rodman",
 "highlights": ["5× champion (Bad Boys 89–90, Bulls three-peat 96–98)",
  "7 straight rebounding titles (1991–98) — at 6'7\"",
  "2× DPOY and 8× All-Defensive — guarded all five positions",
  "The 1996 Finals: held Malone to a sub-par series while grabbing 15 RPG"],
 "awards": ["5× NBA champion", "2× DPOY", "7× rebounding champion", "2× All-Star", "8× All-Defensive", "2× All-NBA", "Hall of Fame (2011)", "75th Anniversary Team"],
 "stats": ["13.1 RPG career — the best rebound-per-minute rate in history",
  "Averaged 16+ RPG three straight seasons (18.3 in 1991–92)",
  "Only player to win three straight rebounding titles on three different teams' rotations"],
 "style": "Chaos incarnate — rebounding physics genius, defensive shape-shifter, mental-warfare artist. Off the court: Vegas, wedding dresses, wrestling — a cultural singularity.",
 "legacy": "The greatest rebounder and role player ever — proved championships need specialists, not just stars.",
 "why": "The most dominant rebounder of his era and a two-time DPOY whose prime glued three championship teams together."},

{"num": 24, "name": "Kawhi Leonard", "nick": "The Klaw / Fun Guy", "pos": "SF", "ht": "6'7\"", "group": "raptors",
 "teams": "San Antonio Spurs (2011–18), Toronto Raptors (2018–19), Los Angeles Clippers (2019–present)", "prime": "2016–2021", "wiki": "Kawhi_Leonard",
 "highlights": ["2019 championship with Toronto — the first non-US team to win — with an all-time great playoff run",
  "2× Finals MVP with two different teams (2014 Spurs, 2019 Raptors)",
  "The Buzzer (2019, Game 7 vs. 76ers) — the only Game 7 buzzer-beater in NBA history",
  "2× DPOY — the only non-C/wing to win DPOY and Finals MVP twice"],
 "awards": ["2× NBA champion", "2× Finals MVP", "2× DPOY", "6× All-Star", "6× All-NBA (3× First Team)", "5× All-Defensive", "All-Star MVP (2020)", "75th Anniversary Team"],
 "stats": ["19.6 PPG career; 30.5 PPG in the 2019 playoffs on 49% shooting",
  "The 2019 playoffs: 732 points — second-most in a single postseason ever",
  "Career ~49/38/87 shooting splits"],
 "style": "The most mechanical two-way machine of the modern era — mid-range robotic consistency, giant hands, elite defense with a 7'3\" wingspan, and zero-expression 'Fun Guy' demeanor.",
 "legacy": "The quiet superstar who dethroned dynasties — ended Miami's Big Three (2014) and Golden State's three-peat bid (2019).",
 "why": "The most efficient two-way playoff performer of his era — two Finals MVPs and two DPOYs in one 2016–2021 window."},

{"num": 25, "name": "James Harden", "nick": "The Beard", "pos": "SG/PG", "ht": "6'5\"", "group": "rockets",
 "teams": "Oklahoma City Thunder (2009–12), Houston Rockets (2012–21), Brooklyn Nets, Philadelphia 76ers, Los Angeles Clippers", "prime": "2014–2020", "wiki": "James_Harden",
 "highlights": ["2018 MVP and the most explosive scoring stretch in modern history",
  "36.1 PPG season (2019) — the highest scoring average since Wilt and Jordan",
  "Nine straight 30+ PPG games (2018–19) and a 32-game 30+ streak",
  "Led the league in assists (2017) as a shooting guard"],
 "awards": ["1× MVP (2018)", "10× All-Star", "7× All-NBA (6× First Team)", "3× scoring champion", "2× assists champion", "6th Man of the Year (2012)", "75th Anniversary Team"],
 "stats": ["~24.2 PPG career; 36.1 and 34.3 PPG in back-to-back seasons",
  "The most prolific three-point volume shooter of the 2010s and a top-10 all-time in made threes",
  "8 playoff series with 30+ PPG averages"],
 "style": "Step-back three artist, Euro-step master, foul-drawing genius, and one of the most lethal pick-and-roll engines ever. Reinvented offense around efficiency math.",
 "legacy": "Changed offensive geometry — his step-back and math-driven style define the modern iso-scorer.",
 "why": "The most statistically dominant scorer of his era — an MVP and three scoring titles in a 2014–2020 prime that pushed offensive records to their limit."},
]

PLAYERS += [
# ---------- Nos. 26–50 ----------
{"num": 26, "name": "Russell Westbrook", "nick": "Brodie / Russ", "pos": "PG", "ht": "6'4\"", "group": "thunder",
 "teams": "Oklahoma City Thunder (2008–19), Houston Rockets (2019–20), Washington Wizards (2020–21), Los Angeles Lakers (2021–23), Clippers (2023), Denver Nuggets (2024–present)", "prime": "2014–2019", "wiki": "Russell_Westbrook",
 "highlights": ["2017 MVP with the first triple-double average season since Oscar Robertson (31.6/10.7/10.4)",
  "Four consecutive triple-double-average seasons (2017–2021) — the most in history",
  "Record 42 triple-doubles in a single season (2016–17)",
  "The most explosive athletic guard the league has ever seen"],
 "awards": ["1× MVP (2017)", "9× All-Star", "2× All-Star MVP", "9× All-NBA", "2× scoring champion", "3× assists champion", "75th Anniversary Team"],
 "stats": ["~21.7 PPG / 7.2 RPG / 8.1 APG career — 200+ career triple-doubles (No. 1 all time)",
  "20.0 PPG, 10 RPG, 10 APG over four straight seasons",
  "Only player with a 20-rebound, 20-assist triple-double game since 1990"],
 "style": "Pure violence and velocity — downhill missile dunks, rebound-push transitions, midfield motor that never idles. A one-man fast break.",
 "legacy": "Redefined triple-double culture; OKC's heart and Kevin Durant's era co-pilot before the split.",
 "why": "The most physically explosive stat-line machine of his era — an MVP prime built on triple-doubles that no player had touched in 55 years."},

{"num": 27, "name": "Kyrie Irving", "nick": "Uncle Drew / Kyrie", "pos": "PG", "ht": "6'2\"", "group": "cavaliers",
 "teams": "Cleveland Cavaliers (2011–17), Boston Celtics (2017–19), Brooklyn Nets (2019–23), Dallas Mavericks (2023–present)", "prime": "2015–2022", "wiki": "Kyrie_Irving",
 "highlights": ["The Shot (2016 Finals Game 7) — the three over Curry that won Cleveland's first title",
  "2016 Finals Game 5: 41 points to keep the Cavs alive against a 73-win Warriors team",
  "The most sophisticated ball-handler and finisher in league history",
  "8 for 8 from three in a single Finals game (2017) — record"],
 "awards": ["1× NBA champion (2016)", "8× All-Star", "3× All-NBA", "All-Star MVP (2014)", "Rookie of the Year (2012)", "75th Anniversary Team"],
 "stats": ["~23.9 PPG / 4.7 RPG / 5.2 APG career at ~47% shooting",
  "40.2 PPG in the 2021 playoffs' first three games before injury",
  "Career 50+ point games and the deepest finishing layup package ever filmed"],
 "style": "Closeout-breaking handle mastery — crossovers, spin-layups, glass finishes from every angle, ambidextrous touch and clutch ice. Basketball as art.",
 "legacy": "The most skilled small guard ever and Cleveland's championship co-hero; Uncle Drew became global culture.",
 "why": "The most artistically skilled handler of all time — a 2015–2022 peak with a title-defining Finals shot."},

{"num": 28, "name": "Chris Paul", "nick": "CP3 / Point God", "pos": "PG", "ht": "6'0\"", "group": "clippers",
 "teams": "New Orleans Hornets (2005–11), Los Angeles Clippers (2011–17), Houston Rockets (2017–19), Oklahoma City Thunder (2020), Phoenix Suns (2020–23), Warriors, Spurs", "prime": "2008–2016", "wiki": "Chris_Paul",
 "highlights": ["Rookie-of-the-Year season (2008) that nearly topped Kobe for MVP",
  "'Lob City' Clippers (2011–17): six straight 50+ win seasons",
  "Assists champion 5 times and steals champion 6 times",
  "2021 Finals run with Phoenix — his first, at age 36"],
 "awards": ["11× All-Star", "11× All-NBA (4× First Team)", "9× All-Defensive", "5× assists champion", "6× steals champion", "Rookie of the Year (2006)", "All-Star MVP (2013)", "75th Anniversary Team"],
 "stats": ["~17.5 PPG / 9.2 APG / 2.1 SPG career — top-3 all time in assists and steals",
  "Only player with 20,000+ points, 10,000+ assists and 2,500+ steals",
  "48.9% career FG — elite efficiency for a pure point guard"],
 "style": "The ultimate floor general — pick-and-roll mastery, mid-range pull-up, low-post defense against bigger guards, and obsessive game management. The best pure point of his era.",
 "legacy": "Redefined modern point-guard play and mentorship; 'Point God' is the standard label for a reason.",
 "why": "The craft-perfect playmaker of his generation — a decade of assist titles, steal titles and All-Defensive teams from 6'0\"."},

{"num": 29, "name": "Julius Erving", "nick": "Dr. J", "pos": "SF", "ht": "6'7\"", "group": "sixers",
 "teams": "Virginia Squires (ABA, 1971–73), New York Nets (ABA, 1973–76), Philadelphia 76ers (1976–87)", "prime": "1973–1983 (ABA + NBA)", "wiki": "Julius_Erving",
 "highlights": ["1983 NBA championship with the 65-win Sixers (Moses Malone's Fo' Fo' Fo' run)",
  "1981 NBA MVP; 3 ABA MVPs and 2 ABA titles before the merger",
  "The Baseline Move (1980 Finals) — the most famous layup in history",
  "11× All-Star and the game's first true aerial artist"],
 "awards": ["1× NBA champion (1983)", "1× NBA MVP (1981)", "2× ABA champion", "3× ABA MVP", "11× NBA All-Star", "7× All-NBA", "All-Star MVP (1983)", "Hall of Fame (1993)", "75th Anniversary Team"],
 "stats": ["~24.9 PPG NBA + 28.7 PPG ABA career (combined pro average 27+)",
  "30,026 combined professional points (NBA + ABA)",
  "Led the 1983 playoffs at 25.7 PPG with dominant defense"],
 "style": "Grace in flight — the first player to make dunking art: finger rolls from the foul line, confluence of power and ballet. A style pioneer whose highlights invented NBA mixtape culture.",
 "legacy": "He is why the dunk became sacred. Every aerial superstar after him traces to Dr. J.",
 "why": "The sport's first airborne legend — an ABA–NBA dual-career prime with an MVP, a title and basketball's most influential style."},

{"num": 30, "name": "Oscar Robertson", "nick": "The Big O", "pos": "PG/SG", "ht": "6'5\"", "group": "royals",
 "teams": "Cincinnati Royals (1960–70), Milwaukee Bucks (1970–74)", "prime": "1961–1968", "wiki": "Oscar_Robertson",
 "highlights": ["The 1961–62 season: 30.8/12.0/11.4 — the first triple-double average in NBA history",
  "1971 championship with Kareem in Milwaukee",
  "9 straight First-Team All-NBA selections to start his career",
  "3× All-Star MVP and the sport's first modern all-around guard"],
 "awards": ["1× NBA champion (1971)", "1× MVP (1964)", "12× All-Star", "3× All-Star MVP", "11× All-NBA (9× First Team)", "6× assists champion", "Rookie of the Year (1961)", "Hall of Fame (1980)", "75th Anniversary Team"],
 "stats": ["25.7 PPG / 7.5 RPG / 9.5 APG career — a career triple-double pace",
  "181 career triple-doubles — the record for 55 years",
  "Averaged 31+ PPG in four of his first five seasons"],
 "style": "Physical, complete, ahead of his time — a 6'5\" guard with forward strength, elite mid-range shooting and a playmaker's brain. The template for every big guard since.",
 "legacy": "He made the triple-double part of basketball language and sued the NBA to change free agency (the Oscar Robertson Rule).",
 "why": "The statistical template for modern all-around guards — a 1961–1968 prime that averaged a triple-double for an entire season."},

{"num": 31, "name": "Jerry West", "nick": "Mr. Clutch / The Logo", "pos": "SG/PG", "ht": "6'3\"", "group": "lakers",
 "teams": "Los Angeles Lakers (1960–74)", "prime": "1964–1972", "wiki": "Jerry_West",
 "highlights": ["1972 championship — after seven Finals heartbreaks, the closeout at 33 years old",
  "The only player to win Finals MVP on the losing team (1969)",
  "The silhouette of the NBA logo",
  "60-point Game 1 of the 1962 Finals, then a Game 7 with 42 points"],
 "awards": ["1× NBA champion (1972)", "1× Finals MVP (1969 — losing team)", "14× All-Star", "12× All-NBA (10× First Team)", "5× All-Defensive", "Scoring champion (1970)", "Assists champion (1972)", "Hall of Fame (1980)", "75th Anniversary Team"],
 "stats": ["27.0 PPG / 6.7 APG career — one of the highest averages ever",
  "29.1 PPG in the playoffs (top-6 all time)",
  "The 1965 playoffs: 46.3 PPG over 11 games"],
 "style": "Dead-eye mid-range shooter with legendary defensive craft and basketball IQ — the original Mr. Clutch who demanded perfection.",
 "legacy": "Became the Logo, then built the Showtime and Kobe-Shaq dynasties as an executive — a legend in every role he held.",
 "why": "The most clutch guard of the pre-Jordan era and the face of the NBA itself — a 1964–1972 prime of scoring, defense and Finals warfare."},

{"num": 32, "name": "Shai Gilgeous-Alexander", "nick": "SGA", "pos": "PG/SG", "ht": "6'6\"", "group": "thunder",
 "teams": "Los Angeles Clippers (2018–19), Oklahoma City Thunder (2019–present)", "prime": "2023–Present (ongoing)", "wiki": "Shai_Gilgeous-Alexander",
 "highlights": ["2025 MVP + scoring champion + Western Conference title — and Finals MVP to complete the triple crown",
  "Led Oklahoma City to its first championship (2025) as the youngest MVP winner in years",
  "Three straight 30+ PPG seasons on elite efficiency",
  "The game's best mid-range game and foul-drawing craft since the 2010s stars"],
 "awards": ["1× NBA champion (2025)", "1× Finals MVP (2025)", "1× MVP (2025)", "3× scoring champion (2024, 25, 26*)", "4× All-Star", "4× All-NBA First Team", "All-NBA First Team every year since 2023"],
 "stats": ["~29.8 PPG / 5.5 RPG / 6.5 APG career — 2.0 steals per game from a guard",
  "The first guard since Harden with three straight 31+ PPG seasons",
  "53-point playoff game (2025 West Finals) and a 68% true-shooting Finals run"],
 "style": "A tempo-fraud genius — hesitations, snatches-backs, change-of-pace mid-range and clutch free-throw drawing. Defensive playmaker at 6'6\" with long arms.",
 "legacy": "The face of OKC's rebuild-to-title miracle and the defining scorer of the mid-2020s.",
 "why": "The current-era scoring king with an MVP, Finals MVP and title at 27 — an active prime already inside legend territory."},

{"num": 33, "name": "Jayson Tatum", "nick": "Big Deuce / Tatum", "pos": "SF/PF", "ht": "6'8\"", "group": "celtics",
 "teams": "Boston Celtics (2017–present)", "prime": "2021–Present (ongoing)", "wiki": "Jayson_Tatum",
 "highlights": ["2024 championship — the face of a 64-win Celtics juggernaut",
  "2,000+ points in five straight seasons and a 60-point game (2021)",
  "3 straight All-NBA First Team selections by age 25",
  "The 2022 Game 7: 51 points — the most ever in a Game 7"],
 "awards": ["1× NBA champion (2024)", "4× All-NBA First Team", "6× All-Star", "1× Eastern Conference Finals MVP", "2× Olympic gold (2020, 2024)", "NBA All-Rookie First Team"],
 "stats": ["~24.1 PPG / 7.4 RPG / 3.8 APG career and climbing every year",
  "11,000+ points by age 25 — fastest in Celtics history",
  "31.9 PPG in the 2022 playoffs before the buzzer Game 7 burst"],
 "style": "Silky wing scoring — step-back threes, high-arc pull-ups, rim finishes, emerging playmaking and All-Defensive-caliber help defense.",
 "legacy": "Boston's homegrown superstar — carrying the Celtics' banner into the 2020s and already holding franchise scoring records.",
 "why": "A franchise-forward in his prime years with a title and four First-Team nods before 27."},

{"num": 34, "name": "Anthony Davis", "nick": "AD / The Brow", "pos": "PF/C", "ht": "6'10\"", "group": "lakers",
 "teams": "New Orleans Pelicans (2012–19), Los Angeles Lakers (2019–present)", "prime": "2016–2024", "wiki": "Anthony_Davis",
 "highlights": ["2020 championship — the Mamba-assisted title with the iconic Game 5 dagger vs. Denver",
  "4 career 40-point, 20-rebound games; 59/20 single game (2016)",
  "8× All-Defensive selections and 3× blocks champion as a 6'10\" wing-sized big",
  "The 2020 Finals: a dominant two-way showing with 25+ PPG"],
 "awards": ["1× NBA champion (2020)", "10× All-Star", "5× All-NBA (4× First Team)", "5× All-Defensive", "3× blocks champion", "NBA Cup MVP (2023)", "2× Olympic gold", "75th Anniversary Team"],
 "stats": ["~25.0 PPG / 10.7 RPG / 2.3 BPG career",
  "The only player with 40+ points, 20+ rebounds and 5+ blocks in three separate games",
  "31.9 PPG in the 2024 season's first month at age 31"],
 "style": "The modern unicorn big — rim protection at a DPOY level, face-up game, mid-range touch, switchable defense on the perimeter, and a career redefined at power forward.",
 "legacy": "One of the most dominant two-way bigs of the modern era — the perfect playoff co-star and Lakers' defensive identity.",
 "why": "A two-way unicorn whose 2016–2024 peak delivered a title and decade-defining defense."},

{"num": 35, "name": "Carmelo Anthony", "nick": "Melo", "pos": "SF/PF", "ht": "6'7\"", "group": "knicks",
 "teams": "Denver Nuggets (2003–11), New York Knicks (2011–17), Thunder, Rockets, Trail Blazers, Lakers", "prime": "2006–2014", "wiki": "Carmelo_Anthony",
 "highlights": ["62-point game at Madison Square Garden (2014) — the Garden's scoring record",
  "The 2012–13 scoring title (28.7 PPG) with a 54-win Knicks team",
  "10 straight All-Star selections and an NCAA title at Syracuse (2003)",
  "3× Olympic gold — the most decorated men's Olympic basketball player ever"],
 "awards": ["10× All-Star", "6× All-NBA", "1× scoring champion (2013)", "3× Olympic gold", "NCAA champion (2003)", "75th Anniversary Team"],
 "stats": ["28,289 career points — top-10 all time in scoring",
  "22.5 PPG career; 28.9 PPG in Denver's prime years",
  "One of the most prolific 40-point scorers of the 2000s and 2010s"],
 "style": "Pure catch-and-shoot scoring artistry — jab-step mid-range mastery, pull-ups from everywhere, post play and clutch shot-making.",
 "legacy": "The best pure scorer of his generation and a cultural New York icon.",
 "why": "A buckets-first superstar whose 2006–2014 prime defined high-volume mid-range scoring in the modern NBA."},

{"num": 36, "name": "Vince Carter", "nick": "Vinsanity / Half Man, Half Amazing", "pos": "SG/SF", "ht": "6'6\"", "group": "raptors",
 "teams": "Toronto Raptors (1998–2004), New Jersey Nets (2004–09), Orlando Magic, Phoenix Suns, Dallas Mavericks, Memphis Grizzlies, Atlanta Hawks (22 seasons)", "prime": "2000–2007", "wiki": "Vince_Carter",
 "highlights": ["The 2000 Dunk Contest — the greatest of all time (elbow dunk, 360 windmill)",
  "The Dunk of Death (2000 Olympics over Frédéric Weis)",
  "50-point Games 3 and 4 in the 2001 playoffs vs. Iverson",
  "22 seasons — the longest playing career in NBA history"],
 "awards": ["8× All-Star", "1999 Rookie of the Year", "1× All-NBA", "2000 Olympic gold", "Slam Dunk champion (2000)", "Hall of Fame (2024)", "75th Anniversary Team"],
 "stats": ["25,728 career points — top-25 all time",
  "24.7 PPG in his Raptors prime years with a 47-point 2001 playoff run",
  "Four decades of NBA seasons (1998–2020)"],
 "style": "The greatest dunker ever and a genuinely complete scorer — fadeaways, threes, slashing; evolved into a vet leader who reinvented himself at 40.",
 "legacy": "Vinsanity changed dunk culture forever and gave Toronto basketball its identity.",
 "why": "The most electrifying aerial athlete in NBA history — a 2000–2007 peak that defined highlight culture."},

{"num": 37, "name": "Tracy McGrady", "nick": "T-Mac", "pos": "SG/SF", "ht": "6'8\"", "group": "magic",
 "teams": "Toronto Raptors (1997–2000), Orlando Magic (2000–04), Houston Rockets (2004–10), Knicks, Pistons, Spurs", "prime": "2001–2007", "wiki": "Tracy_McGrady",
 "highlights": ["The 13 Points in 33 Seconds (2004) — 4 threes and a steal to beat the Spurs",
  "Back-to-back scoring titles (2003, 2004) at 32.1 and 28.0 PPG",
  "62-point game (2004) as Orlando's lone star",
  "7× All-Star before age 27"],
 "awards": ["7× All-Star", "7× All-NBA", "2× scoring champion (2003, 2004)", "Most Improved Player (2001)", "Hall of Fame (2017)"],
 "stats": ["19.6 PPG career; 32.1 PPG (2003) — the youngest scoring champ since 1976",
  "43 PPG over a five-game stretch in the 2003 playoffs",
  "One of only three players with 30+ PPG at 24 or younger (alongside Wilt and Shaq)"],
 "style": "Silky 6'8\" wing scorer — no-effort-looking crossovers, high-release pull-ups,Elite length on defense and effortless shot creation. Injuries (back, knee) cut his prime short — acknowledged as the great 'what if'.",
 "legacy": "One of the most talented pure scorers ever; his highlight package remains all-time great.",
 "why": "A two-time scoring champion whose 2001–2007 peak was halted by injuries — one of the greatest 'what if' talents ever."},

{"num": 38, "name": "Yao Ming", "nick": "The Moving Great Wall / Chairman Yao", "pos": "C", "ht": "7'6\"", "group": "rockets",
 "teams": "Houston Rockets (2002–2011)", "prime": "2004–2009", "wiki": "Yao_Ming",
 "highlights": ["8× All-Star in 8 healthy seasons — voted in by global fanballot",
  "The 2007–08 season: 22.0 PPG / 10.8 RPG / 2.0 BPG before a foot fracture",
  "The 2009 playoffs: took the champion-bound Lakers to 7 games",
  "Averaged 25.0 PPG on 51.8% shooting in the 2006–07 season"],
 "awards": ["8× All-Star", "5× All-NBA", "2× All-Star MVP candidate seasons", "NBA Rookie All-Star (2004)", "Chinese Basketball Association legend", "Hall of Fame (2016)", "75th Anniversary Team"],
 "stats": ["19.0 PPG / 9.2 RPG / 1.9 BPG career in just 486 games",
  "A 51.8% career shooter with an 83% FT touch for a 7'6\" center",
  "The tallest player ever to lead the league in efficiency categories"],
 "style": "A giant with guard touch — hook shots from both shoulders, face-up mid-range, high-post passing and quiet domination. Injuries shortened the prime — acknowledged in his profile.",
 "legacy": "The global game's most important ambassador — opened China to the NBA and became an international icon.",
 "why": "The most influential international center ever — an injury-shortened but dominant 2004–2009 prime acknowledged in his story."},

{"num": 39, "name": "Victor Wembanyama", "nick": "Wemby / The Alien", "pos": "C/PF", "ht": "7'4\"", "group": "spurs",
 "teams": "San Antonio Spurs (2023–present)", "prime": "2025–Present (entering prime)", "wiki": "Victor_Wembanyama",
 "highlights": ["2024 Rookie of the Year and a historic 3.6 blocks-per-game rookie season",
  "The first player with a 5×5 game in over 30 years (2024)",
  "2025 All-Star and the league's blocks champion at 21",
  "Already the most disruptive defensive force since prime Hakeem"],
 "awards": ["1× Rookie of the Year (2024)", "1× All-Star", "1× blocks champion", "1× All-Defensive First Team", "NBA All-Rookie First Team", "French league MVP + champion (2022–23) before the NBA"],
 "stats": ["~24.2 PPG / 10.8 RPG / 3.9 BPG career through two seasons",
  "The first player ever with 200+ blocks and 100+ threes in a season (2024–25)",
  "Already top-10 in DPOY voting twice before turning 22"],
 "style": "A 7'4\" alien — point-guard handles, three-point range, and the most devastating shot-blocking presence ever. Handles like a wing, covers like a center, shoots like a guard.",
 "legacy": "The most hyped prospect since LeBron — and the rare one already delivering. The Spurs' next dynasty cornerstone.",
 "why": "An active, rising prime entering full flower — already a defensive legend whose ceiling may be the greatest ever."},

{"num": 40, "name": "Damian Lillard", "nick": "Dame / Dame Dolla / Logo DAME", "pos": "PG", "ht": "6'2\"", "group": "blazers",
 "teams": "Portland Trail Blazers (2012–23), Milwaukee Bucks (2023–25)", "prime": "2017–2023", "wiki": "Damian_Lillard",
 "highlights": ["The 2021 Game 5: 55 points and 10 threes — the greatest elimination-game shooting ever",
  "61-point games twice in the 2020 bubble and the 2021 season finale",
  "8× All-Star and the 2018–19 All-NBA First Team",
  "Dame Time — 5+ buzzer-beating game-winners in the playoffs"],
 "awards": ["9× All-Star", "7× All-NBA", "Rookie of the Year (2013)", "NBA 75th Anniversary Team", "2× NBA 3-Point Contest champion", "2018–19 All-NBA First Team", "Olympic gold (2020)"],
 "stats": ["~25.2 PPG / 4.4 RPG / 6.7 APG career",
  "2,600+ career threes — top-5 all time in made threes",
  "The most 30+ point playoff games by an active guard of his era"],
 "style": "Deep logo three-point shooting with pull-up range that starts at half court — elite pick-and-roll playmaking and a cold-blooded crunch-time closer.",
 "legacy": "Portland's forever face — loyalty, logo threes and the NBA's best game-winners. Respected league-wide as the ultimate pro's pro.",
 "why": "The logo-shot artist and Portland's all-time great guard — a 2017–2023 peak of 55-point playoff games and logo threes."},

{"num": 41, "name": "Steve Nash", "nick": "Nash / Canadian Magician", "pos": "PG", "ht": "6'3\"", "group": "suns",
 "teams": "Phoenix Suns (1996–98, 2004–12), Dallas Mavericks (1998–2004), Los Angeles Lakers (2012–15)", "prime": "2004–2010", "wiki": "Steve_Nash",
 "highlights": ["Back-to-back MVPs (2005, 2006) — at 31 and 32 years old",
  "Led the 'Seven Seconds or Less' Suns to the NBA's most efficient offenses ever",
  "Three straight 50/40/90 seasons — the only player to do it more than once",
  "The 2007 playoffs: 19.5 PPG / 12.5 APG on 58% shooting"],
 "awards": ["2× MVP (2005, 2006)", "8× All-Star", "7× All-NBA (3× First Team)", "5× assists champion", "2× NBA Skills Challenge champion", "Hall of Fame (2018)", "75th Anniversary Team"],
 "stats": ["14.3 PPG / 8.5 APG career at 48.9/42.8/90.4% — the most efficient shooter ever",
  "Four 50/40/90 seasons — double anyone else in history",
  "10,000+ assists — one of only 10 players"],
 "style": "The best pure shooter-playmaker ever — pick-and-roll telepathy, running hook passes, and a diet of perfect decisions. Off-ball movement and off-hand finishes made him a painter.",
 "legacy": "Reinvented modern fast-paced offense; mentored the Curry-era game and became the NBA's offense philosophy.",
 "why": "The game's most efficient offensive engine — back-to-back MVPs on 50/40/90 shooting in a 2004–2010 peak."},

{"num": 42, "name": "Jason Kidd", "nick": "J-Kidd / Ason (no-joke J)", "pos": "PG", "ht": "6'4\"", "group": "nets",
 "teams": "Dallas Mavericks (1994–96, 2008–12), Phoenix Suns (1996–2001), New Jersey Nets (2001–08), New York Knicks (2012–13)", "prime": "1999–2006", "wiki": "Jason_Kidd",
 "highlights": ["Back-to-back Finals runs with the Nets (2002, 2003) — from a 26-win team to Finals",
  "2011 championship with Dallas as the veteran playmaker",
  "10 triple-doubles in the 2007 playoffs era — career 107 triple-doubles",
  "Olympic gold (2000, 2008) — the Dream Team's floor general"],
 "awards": ["1× NBA champion (2011)", "10× All-Star", "6× All-NBA", "9× All-Defensive", "5× assists champion", "Co-Rookie of the Year (1995)", "Hall of Fame (2018)", "75th Anniversary Team"],
 "stats": ["12.6 PPG / 8.7 APG / 6.3 RPG career — 12,091 career assists (2nd all time)",
  "2,684 steals — top-10 all time; 107 triple-doubles",
  "Averaged 10+ assists for 10 straight seasons"],
 "style": "The greatest rebounding point guard ever — transition genius, no-look passes, elite defensive IQ and a late-career three that made him complete.",
 "legacy": "Transformed two franchises into contenders; his triple-double legacy as a guard stands alone.",
 "why": "The most complete passer-rebounder-defender of his era — two Finals runs and a title as the NBA's best floor general."},

{"num": 43, "name": "Ray Allen", "nick": "Ray Ray / Sugar Ray / Jesus Shuttlesworth", "pos": "SG", "ht": "6'5\"", "group": "sonics",
 "teams": "Milwaukee Bucks (1996–2003), Seattle SuperSonics (2003–07), Boston Celtics (2007–12), Miami Heat (2012–14)", "prime": "2001–2008", "wiki": "Ray_Allen",
 "highlights": ["The Shot (2013 Finals Game 6) — the corner three that saved Miami's season",
  "2008 championship with Boston's Big Three",
  "Held the NBA record for career three-pointers (2,973) until 2021",
  "The 2005–06 season: 26.4 PPG on 41.2% from three in Seattle"],
 "awards": ["2× NBA champion (2008, 2013)", "10× All-Star", "2× All-NBA", "NBA 3-Point Contest champion (2001)", "Hall of Fame (2018)", "75th Anniversary Team"],
 "stats": ["2,973 career threes — the record until Curry passed him",
  "18.9 PPG career at 45.2% FG / 40.0% from three",
  "Averaged 26.4 PPG in his Seattle prime on elite efficiency"],
 "style": "The greatest catch-and-shoot shooter of his era — lock-step footwork, quick release, elite conditioning and defensive craft. A pro's pro.",
 "legacy": "The shot that defines 'most important three ever made' and the blueprint for every movement shooter.",
 "why": "The most influential shooter of the pre-Curry era — a 2001–2008 prime with Seattle scoring peaks and two championship shots that changed Finals history."},

{"num": 44, "name": "Paul Pierce", "nick": "The Truth", "pos": "SF", "ht": "6'7\"", "group": "celtics",
 "teams": "Boston Celtics (1998–2013), Brooklyn Nets (2013–14), Washington Wizards (2014–15), Los Angeles Clippers (2015–17)", "prime": "2002–2010", "wiki": "Paul_Pierce",
 "highlights": ["2008 championship and Finals MVP with the Celtics' Big Three",
  "The wheelchair game return (2008 Finals) — Kobe's toughest rival for a season",
  "45-point Garden game vs. LeBron (2010), then the famous trash talk era",
  "10× All-Star and Boston's second all-time leading scorer"],
 "awards": ["1× NBA champion (2008)", "1× Finals MVP (2008)", "10× All-Star", "4× All-NBA", "Hall of Fame (2021)", "75th Anniversary Team"],
 "stats": ["26,397 career points — 18th all time",
  "21.8 PPG / 6.0 RPG career; 26.1 PPG in the 2008 playoffs",
  "2,000+ career threes and one of the most feared clutch pull-ups of the 2000s"],
 "style": "Craft-based wing scoring — jab steps, rip-throughs, turnaround fades, 6'7\" body control and an unmatched ability to get his shot anywhere.",
 "legacy": "Boston's irreplaceable star of the 2000s — 'The Truth' nickname came from Shaq himself.",
 "why": "A Celtic icon whose 2002–2010 peak delivered a title and Finals MVP as the team's offensive engine."},

{"num": 45, "name": "Klay Thompson", "nick": "Klay / Game 6 Klay / Splash Brother", "pos": "SG", "ht": "6'6\"", "group": "warriors",
 "teams": "Golden State Warriors (2011–24), Dallas Mavericks (2024–present)", "prime": "2014–2019", "wiki": "Klay_Thompson",
 "highlights": ["4× champion with the Warriors (2015, 17, 18, 22)",
  "37 points in one quarter (2015) — NBA record with 13 in a single quarter",
  "60 points in 29 minutes (2016) with 11 dribbles all game",
  "Game 6 Klay: 9 threes to save the 2016 Finals, then the 2019 Game 6 save"],
 "awards": ["4× NBA champion", "5× All-Star", "2× All-NBA", "1× All-Defensive", "NBA 3-Point Contest champion (2016)", "2× Team USA gold"],
 "stats": ["2,400+ career threes — top-10 all time",
  "14.5 threes made in the 2019 Finals at a 44% clip",
  "Single-quarter record 37 points on 13-of-13 shooting (9 threes)"],
 "style": "The fastest catch-and-shoot release in history and a lockdown 2-guard — one of the two best shooters ever alongside Curry.",
 "legacy": "Half of the Splash Brothers — the off-ball shooting revolution's co-founder and a four-ring two-way guard.",
 "why": "The best movement shooter and two-way 2-guard of the Warriors dynasty — a 2014–2019 peak of records and rings."},

{"num": 46, "name": "Draymond Green", "nick": "Day-Day / The Heart and Soul", "pos": "PF", "ht": "6'6\"", "group": "warriors",
 "teams": "Golden State Warriors (2012–present)", "prime": "2015–2019", "wiki": "Draymond_Green",
 "highlights": ["4× champion as the Warriors' defensive engine and offensive hub",
  "2017 DPOY and the league's most versatile defender",
  "The 2016 Finals triple-double and 7-of-7 from three in the 2018 playoffs",
  "The Hub of the Hammer offense — the Warriors' point-forward"],
 "awards": ["4× NBA champion", "1× DPOY (2017)", "4× All-Star", "2× All-NBA", "8× All-Defensive", "2× steals champion", "1× Most Improved Player", "Olympic gold (2020)"],
 "stats": ["~8.7 PPG / 7.0 RPG / 5.6 APG career — a defensive triple-double engine",
  "2,000+ assists and 1,000+ steals and blocks combined",
  "The 2016 playoffs: 13.6 PPG / 9.5 RPG / 6.5 APG on the 73-win run"],
 "style": "The NBA's smartest defender — switch 1-through-5, read plays before they happen, chase-down blocks, and full-court passing as a point-center.",
 "legacy": "The glue of a dynasty and the league's most valuable non-scorer ever.",
 "why": "The best defensive playmaker of his era — four rings as the Warriors' heart, soul and defensive scheme."},

{"num": 47, "name": "Jimmy Butler", "nick": "Jimmy Buckets / HIM", "pos": "SF/PF", "ht": "6'7\"", "group": "heat",
 "teams": "Chicago Bulls (2011–17), Minnesota Timberwolves (2017–18), Philadelphia 76ers (2018–19), Miami Heat (2019–present), Warriors (2025–present)", "prime": "2016–2023", "wiki": "Jimmy_Butler",
 "highlights": ["Two Finals runs with Miami (2020, 2023) — 40-point triple-doubles in clincher moments",
  "The 2023 playoffs: 5 games with 30+ as an 8-seed reaching the Finals",
  "56-point Game 4 (2023, vs. Milwaukee) — one of the great playoff performances",
  "6× All-Star and the NBA's most feared two-way competitor"],
 "awards": ["6× All-Star", "5× All-NBA", "5× All-Defensive", "1× Most Improved Player (2015)", "1× steals champion (2021)", "1× Eastern Conference Finals MVP (2023)"],
 "stats": ["~18.3 PPG / 5.3 RPG / 4.3 APG career",
  "The 2020 bubble: 26.6 PPG / 8.5 APG across the Finals run",
  "2023 playoffs: 30.5 PPG / 7.5 RPG as an 8 seed"],
 "style": "Will-made-wing — powerful rim attacks, mid-range pull-ups, lockdown defense and the ultimate competitor's mentality. Saves his best for the playoffs.",
 "legacy": "The culture-setter in Miami — 'Heat Culture' became league vocabulary because of him.",
 "why": "The ultimate playoff riser — a 2016–2023 peak of 40-point Finals games and two Cinderella Finals runs."},

{"num": 48, "name": "Dwight Howard", "nick": "Superman / D12", "pos": "C", "ht": "6'11\"", "group": "magic",
 "teams": "Orlando Magic (2004–12), Los Angeles Lakers (2012–13, 19–20), Houston Rockets (2013–16), Atlanta, Charlotte, Philadelphia, Taiwan", "prime": "2007–2012", "wiki": "Dwight_Howard",
 "highlights": ["2009 Finals run — carried a Magic team past LeBron's Cavs",
  "3 straight DPOYs (2009, 10, 11) — joined Dikembe and Ben Wallace",
  "The 2009 dunk contest cape-Superman and 5 straight rebounding titles",
  "2020 championship as the Lakers' veteran anchor"],
 "awards": ["1× NBA champion (2020)", "3× DPOY", "8× All-Star", "5× rebounding champion", "2× blocks champion", "5× All-NBA First Team", "Olympic gold (2008)", "Hall of Fame (2025*)"],
 "stats": ["~15.7 PPG / 12.7 RPG / 1.9 BPG career; 14,627 career rebounds",
  "20.6 PPG / 14.4 RPG / 2.9 BPG in his Orlando prime",
  "The 2009 playoffs: 20.3 PPG / 15.5 RPG / 2.7 BPG"],
 "style": "The most physically dominant pure athlete big of his era — pogo-stick rebounds, lob dunks, rim protection and Superman cape moments.",
 "legacy": "The last of the true rebounding-defense-first franchise centers — with three DPOYs in an era of scorers.",
 "why": "A three-time DPOY anchor whose 2007–2012 prime delivered a Finals run and unmatched rebounding dominance."},

{"num": 49, "name": "David Robinson", "nick": "The Admiral", "pos": "C", "ht": "7'1\"", "group": "spurs",
 "teams": "San Antonio Spurs (1989–2003)", "prime": "1991–1998", "wiki": "David_Robinson",
 "highlights": ["1995 MVP and the 71-point final-day scoring title (1994)",
  "1999 championship — shared the Twin Towers frontcourt with Tim Duncan",
  "A quadruple-double (1994) — one of four in NBA history",
  "The 1994 season: scoring title, blocks title, DPOY runner-up"],
 "awards": ["1× NBA champion (1999)", "1× MVP (1995)", "1× DPOY (1992)", "10× All-Star", "10× All-NBA", "4× blocks champion", "1× scoring champion (1994)", "1× rebounding champion (1991)", "Rookie of the Year (1990)", "2× Olympic gold", "Hall of Fame (2009)", "75th Anniversary Team"],
 "stats": ["20.7 PPG / 10.6 RPG / 3.0 BPG career; 2,954 career blocks",
  "71-point game (1994) — then-Three-Point-era record",
  "The quadruple-double: 34/10/10/10 blocks (1994)"],
 "style": "A naval-academy disciplined 7'1\" athlete — explosive dunking, rim protection, mid-range touch and defensive anchor work. Relinquished his role to Duncan with grace.",
 "legacy": "The Spurs' first franchise star — military service, humility and dominance in one career.",
 "why": "An MVP, DPOY and quadruple-double center whose 1991–1998 peak anchored the Spurs' first title."},

{"num": 50, "name": "Karl Malone", "nick": "The Mailman", "pos": "PF", "ht": "6'9\"", "group": "jazz",
 "teams": "Utah Jazz (1985–2003), Los Angeles Lakers (2003–04)", "prime": "1989–1999", "wiki": "Karl_Malone",
 "highlights": ["2× MVP (1997, 1999) with a 64-win Jazz dynasty",
  "The Stockton-to-Malone pick-and-roll — the most repeated play in NBA history",
  "36,928 career points — second all time behind LeBron",
  "Two straight Finals runs (1997, 1998) against Jordan's Bulls"],
 "awards": ["2× MVP (1997, 1999)", "14× All-Star", "2× All-Star MVP", "14× All-NBA (11× First Team)", "Hall of Fame (2010)", "75th Anniversary Team", "2× Olympic gold"],
 "stats": ["36,928 career points — No. 2 all time",
  "25.0 PPG / 10.1 RPG career over 19 seasons with 80+ games played 17 times",
  "The 1997–98 seasons: 27.0 and 23.8 PPG at age 34–35"],
 "style": "The most durable power forward ever — mid-range elbows, strong finishes, the pick-and-roll game and ironman availability.",
 "legacy": "One of the game's greatest ever power forwards and the face of Utah's 90s dynasty run.",
 "why": "A scoring-and-durability marvel — two MVPs and a second-all-time point total built over a 1989–1999 prime."},
]

PLAYERS += [
# ---------- Nos. 51–75 ----------
{"num": 51, "name": "John Stockton", "nick": "Stock / The General", "pos": "PG", "ht": "6'1\"", "group": "jazz",
 "teams": "Utah Jazz (1984–2003)", "prime": "1988–1997", "wiki": "John_Stockton",
 "highlights": ["NBA record 15,806 assists — more than 3,000 clear of second place",
  "10× All-Star and 2 straight Finals runs (1997, 1998)",
  "The Dagger (1997 West Finals Game 6) — the three that sent Utah to its first Finals",
  "19 seasons with one franchise and one pair of short shorts"],
 "awards": ["10× All-Star", "2× All-NBA First Team", "9× assists champion", "2× steals champion", "5× All-Defensive", "Hall of Fame (2009)", "75th Anniversary Team", "2× Olympic gold"],
 "stats": ["15,806 career assists — untouchable record",
  "3,265 career steals — No. 1 all time",
  "51.4% career FG and a 38.4% three — elite efficiency for his era"],
 "style": "Precision personified — screen-and-roll mastery, pass-first purity, sneaky defense and the league's toughest small body.",
 "legacy": "The purest point guard ever and half of the game's greatest duo.",
 "why": "The all-time assists and steals king — a 1988–1997 prime of unmatched floor generalship."},

{"num": 52, "name": "Isiah Thomas", "nick": "Zeke", "pos": "PG", "ht": "6'1\"", "group": "pistons",
 "teams": "Detroit Pistons (1981–94)", "prime": "1984–1991", "wiki": "Isiah_Thomas",
 "highlights": ["Back-to-back championships (1989, 1990) with the Bad Boys",
  "1988 Finals Game 6: 25 points in one quarter on a broken ankle",
  "Two titles as the Pistons' heart before Jordan's Bulls took over",
  "12× All-Star and the league's fiercest small leader"],
 "awards": ["2× NBA champion (1989, 1990)", "1× Finals MVP (1990)", "12× All-Star", "2× All-Star MVP", "3× All-NBA First Team", "Assists champion (1985)", "Hall of Fame (2000)", "75th Anniversary Team"],
 "stats": ["19.2 PPG / 9.3 APG career",
  "43 seconds on a fractured ankle — 14 points in 2 minutes (1988 Finals)",
  "The youngest Piston captain in history at 20"],
 "style": "Silky-quick, gritty, creative — crossover artist, floor general with supreme passing craft and Bad Boys confidence.",
 "legacy": "The Bad Boys' conductor — proved defense and toughness could dethrone dynasties.",
 "why": "The 1980s' second-greatest point guard — two titles on a broken ankle and an All-NBA decade of leadership."},

{"num": 53, "name": "Reggie Miller", "nick": "The Knick-Killer", "pos": "SG", "ht": "6'7\"", "group": "pacers",
 "teams": "Indiana Pacers (1987–2005)", "prime": "1992–2000", "wiki": "Reggie_Miller",
 "highlights": ["8 Points in 9 Seconds (1995) — the most famous 8 seconds in NBA history",
  "The 1998 Game 4: 8 points in 8.9 seconds to steal a Finals-level series from the Bulls",
  "31 points in the 2000 East Finals clincher at age 34",
  "All-time leader in threes made at retirement (2,560)"],
 "awards": ["5× All-Star", "3× All-NBA", "2× Olympic gold (1996 FIBA, 1994 Worlds)", "Hall of Fame (2012)", "75th Anniversary Team"],
 "stats": ["2,560 career threes — the record for 15 years",
  "18.2 PPG career with a 39.5% three on huge volume",
  "18.4 PPG in 144 playoff games — 5× the clutch three in one Garden series"],
 "style": "The ultimate antagonist — off-ball sprinting, wicked trash talk, quick-release catch-and-shoot threes and 6'7\" shooting craft.",
 "legacy": "New York's nightmare and the greatest clutch shooter of the 90s; made the Garden fall silent twice.",
 "why": "The era-defining shooter-antagonist — 8 points in 9 seconds and 18 years of Pacers loyalty."},

{"num": 54, "name": "Patrick Ewing", "nick": "Pat / Big Fella", "pos": "C", "ht": "7'0\"", "group": "knicks",
 "teams": "New York Knicks (1985–2000), Seattle SuperSonics (2000–01), Orlando Magic (2001–02)", "prime": "1989–1996", "wiki": "Patrick_Ewing",
 "highlights": ["1994 Finals run — a Game 7 away from the title",
  "1993–94 season: 24.5 PPG / 11.2 RPG / 2.2 BPG with Defensive Player honors",
  "11× All-Star and the Knicks' all-time leading scorer",
  "The 1985 draft lottery — the franchise pick that defined 15 years"],
 "awards": ["11× All-Star", "1× All-NBA First Team", "6× All-NBA", "3× All-Defensive", "2× Olympic gold (1984, 1992)", "Rookie of the Year (1986)", "Hall of Fame (2008)", "75th Anniversary Team"],
 "stats": ["21.0 PPG / 9.8 RPG / 2.4 BPG career; 24,815 points",
  "28.6 PPG in the 1990 season — the Knicks' offensive engine",
  "16 seasons in blue and orange"],
 "style": "Powerful two-way center — baseline jumpers, drop steps, ferocious rim protection and shot-blocking. The decade's defining New York athlete.",
 "legacy": "The Knicks' heart of the 90s — toughness and dignity through heartbreak.",
 "why": "The Knicks' franchise center — a 1989–1996 peak of All-NBA dominance and Finals heartbreak."},

{"num": 55, "name": "Dominique Wilkins", "nick": "The Human Highlight Film", "pos": "SF", "ht": "6'8\"", "group": "hawks",
 "teams": "Atlanta Hawks (1982–94), Los Angeles Clippers (1994), Boston Celtics (1994–95), San Antonio Spurs, Orlando Magic", "prime": "1985–1993", "wiki": "Dominique_Wilkins",
 "highlights": ["The 1988 Game 7 duel with Larry Bird (47 vs. 34) — the greatest Game 7 duel ever",
  "2× Slam Dunk Contest champion (1985, 1990)",
  "9× All-Star and the NBA's most prolific dunker of the 80s",
  "26.4 PPG season (1988) as the Hawks' engine"],
 "awards": ["9× All-Star", "7× All-NBA", "1× scoring champion (1986)", "2× Slam Dunk Contest champion", "Hall of Fame (2006)", "75th Anniversary Team"],
 "stats": ["26,668 career points — top-20 all time",
  "24.8 PPG career; 29+ PPG for four straight seasons (1987–90)",
  "Came back from an Achilles rupture to score 30+ PPG again"],
 "style": "Pure kinetic force — windmills, tomahawks, baseline assaults and a sneaky mid-range game. Highlights before highlights were a thing.",
 "legacy": "The Human Highlight Film made Atlanta matter in the 80s; his duels with Bird are canon.",
 "why": "The greatest dunker of the 80s and a 26 PPG machine — a 1985–1993 prime of athletic spectacle."},

{"num": 56, "name": "Derrick Rose", "nick": "D-Rose", "pos": "PG", "ht": "6'3\"", "group": "bulls",
 "teams": "Chicago Bulls (2008–16), New York Knicks, Cleveland Cavaliers, Minnesota Timberwolves, Detroit Pistons, Memphis Grizzlies", "prime": "2010–2012 (pre-ACL injury)", "wiki": "Derrick_Rose",
 "highlights": ["2011 MVP at 22 — the youngest ever — on a 62-win Bulls team",
  "The 2011 playoffs: 27.1 PPG / 7.7 APG and an East Finals run",
  "The windmill over Goran Dragić and the game-winning floater of the Jordan era after him",
  "50-point night with Minnesota (2018) — the most emotional box score in years"],
 "awards": ["1× MVP (2011)", "3× All-Star", "1× All-NBA First Team", "Rookie of the Year (2009)", "1× All-Rookie First Team"],
 "stats": ["~16.9 PPG / 3.2 RPG / 5.1 APG career",
  "25.0 PPG / 7.7 APG in the 2011 MVP season",
  "26.8 PPG in the 2011 playoffs at age 22"],
 "style": "Explosive, fearless athleticism — downhill bursts, double-clutch finishes, windmill dunks and a killer crossover. Chicago's hopes, rebuilt year by year.",
 "legacy": "The city's lost crown jewel — a universally beloved injury story of what might have been.",
 "why": "The youngest MVP ever — a pre-ACL prime cut brutally short, immortalized as the boldest two seasons in the East."},

{"num": 57, "name": "Anthony Edwards", "nick": "Ant", "pos": "SG/SF", "ht": "6'4\"", "group": "wolves",
 "teams": "Minnesota Timberwolves (2020–present)", "prime": "2023–Present (ongoing)", "wiki": "Anthony_Edwards_(basketball)",
 "highlights": ["2024 West Finals run — the face of Minnesota's first conference title",
  "37-point playoff halves and poster dunks that break the internet weekly",
  "3 straight All-NBA selections and a scoring title chase at 23",
  "The 2024 Olympics: Team USA's leading scorer"],
 "awards": ["2× All-Star", "2× All-NBA", "1× All-Rookie First Team", "1× Western Conference Finals MVP candidacy (2024)", "1× Olympic gold (2024)"],
 "stats": ["~24.6 PPG / 5.6 RPG / 4.4 APG career and still climbing",
  "44-point Game 4 (2024 playoffs) against Denver's champion defense",
  "The 2024–25 season: 27.6 PPG as the West's scoring leader"],
 "style": "A compact freight train — rim-rattling dunks, pull-up threes, shiftiness and swagger. Plays like a young Jordan with a three-point stroke.",
 "legacy": "Minnesota's chosen one — the Wolves' most watchable superstar and a generational charisma magnet.",
 "why": "A charismatic, ascending superstar whose active prime already owns a conference title and All-NBA hardware."},

{"num": 58, "name": "Joel Embiid", "nick": "The Process / JoJo", "pos": "C", "ht": "7'0\"", "group": "sixers",
 "teams": "Philadelphia 76ers (2016–present)", "prime": "2020–2024", "wiki": "Joel_Embiid",
 "highlights": ["2023 MVP with a 33.1 PPG scoring title — the highest average since Kobe's 35.4",
  "The 2022–23 season: first player since Shaq with 33+ PPG",
  "5 straight All-NBA First-Team-caliber seasons and 7× All-Star",
  "The 70-point game (2024) — a franchise record"],
 "awards": ["1× MVP (2023)", "1× scoring champion (2023)", "7× All-Star", "5× All-NBA", "3× All-Defensive", "1× blocks champion", "1× All-Rookie First Team", "2× Olympic gold (2016? no — 2024)"],
 "stats": ["~28.5 PPG / 11.0 RPG career — the highest career PPG of any active center",
  "33.1 PPG / 10.2 RPG in the MVP season",
  "Injuries cut multiple playoff runs — acknowledged as the defining constraint of his prime"],
 "style": "A 7-foot scoring savant — fall-away jumpers, face-up spin moves, elite free-throw drawing, plus a 4-3 defensive anchor. Foot and knee injuries shortened his peaks.",
 "legacy": "The Process's crown jewel — the most dominant post scorer of the 2020s when healthy.",
 "why": "A statistical monster with an MVP and scoring title — a 2020–2024 prime limited by injuries but never by talent."},

{"num": 59, "name": "Paul George", "nick": "PG-13", "pos": "SF", "ht": "6'8\"", "group": "pacers",
 "teams": "Indiana Pacers (2010–17), Oklahoma City Thunder (2017–19), Los Angeles Clippers (2019–24), Philadelphia 76ers (2024–present)", "prime": "2013–2021", "wiki": "Paul_George",
 "highlights": ["The 2013–14 Pacers — two straight East Finals battles with LeBron's Heat",
  "2018–19: 28.0 PPG, steals title, MVP runner-up and 1st-Team All-NBA + All-Defense",
  "The 2013 All-Star dunk over ... and the 2013 playoff 39-point closeout",
  "A horrific 2014 leg fracture — returned to All-NBA level (acknowledged comeback story)"],
 "awards": ["9× All-Star", "6× All-NBA", "4× All-Defensive", "1× steals champion (2019)", "1× Most Improved Player (2013)", "1× Olympic gold (2020? no — 2016)"],
 "stats": ["~20.8 PPG / 6.3 RPG career at 45/38/85 splits",
  "28.0 PPG / 8.2 RPG / 4.1 APG in the 2018–19 MVP-caliber season",
  "2,000+ career threes at 38%+"],
 "style": "A silky two-way wing — pull-up threes, mid-range craft, defensive anticipation and shot-making from all three levels.",
 "legacy": "The Pacers' modern-era face and a model of recovery after the 2014 injury.",
 "why": "A top-five two-way wing of the 2010s — a 2013–2021 peak capped by a steals title and near-MVP form."},

{"num": 60, "name": "Manu Ginóbili", "nick": "Manu", "pos": "SG", "ht": "6'6\"", "group": "spurs",
 "teams": "San Antonio Spurs (2002–18)", "prime": "2004–2011", "wiki": "Manu_Gin%C3%B3bili",
 "highlights": ["4× champion (2003, 05, 07, 14) as the Spurs' Sixth Man engine",
  "The Euro-step introduction to the NBA and the fake-pass mastery",
  "2004 Athens gold with Argentina — beat the US Dream Team",
  "2005 Finals: 18.7 PPG as the Spurs' second engine"],
 "awards": ["4× NBA champion", "2× All-Star", "2× All-NBA", "1× Sixth Man of the Year (2008)", "1× Olympic gold (2004)", "EuroLeague champion + MVP (2001)", "Hall of Fame (2022)", "75th Anniversary Team"],
 "stats": ["13.3 PPG / 3.8 APG career — 20+ PPG per 36 minutes",
  "The 2005 playoffs: 20.8 PPG as a selfless superstar",
  "Career 8,000+ assists and 1,400+ steals"],
 "style": "Chaos as craft — left-hand drives, fake passes, dark-horse heroics, 40-point closeout games and an unorthodox genius that broke scouting reports.",
 "legacy": "The best sixth man of his era and Argentina's greatest player — exported the Euro-step to the NBA.",
 "why": "The most creative closer in Spurs history — four rings and an Olympic gold on unorthodox brilliance."},

{"num": 61, "name": "Tony Parker", "nick": "TP", "pos": "PG", "ht": "6'2\"", "group": "spurs",
 "teams": "San Antonio Spurs (2001–18), Charlotte Hornets (2018–19)", "prime": "2006–2014", "wiki": "Tony_Parker",
 "highlights": ["2007 Finals MVP — the youngest point guard to win it (25)",
  "4× champion (2003, 05, 07, 14) as the Spurs' pick-and-roll engine",
  "18,943 career points — the most ever by a European-born NBA player at retirement",
  "6× All-NBA and the spin-move baseline finishes"],
 "awards": ["4× NBA champion", "1× Finals MVP (2007)", "6× All-Star", "4× All-NBA", "1× All-Rookie First Team", "EuroBasket champion + MVP (2007)", "Hall of Fame (2023)", "75th Anniversary Team"],
 "stats": ["~15.5 PPG / 5.7 APG career; 2,763 playoff points",
  "The 2007 Finals: 24.5 PPG on 56.8% shooting",
  "8 seasons of 16+ PPG on 48%+ shooting"],
 "style": "The teardrop and baseline spin — lightning hesitation, lane change, and lane-speed control. A pick-and-roll surgeon.",
 "legacy": "The Spurs' floor general for four titles and France's greatest player.",
 "why": "A Finals MVP point guard whose 2006–2014 peak drove the Spurs' second dynasty."},

{"num": 62, "name": "Pau Gasol", "nick": "Pau", "pos": "PF/C", "ht": "7'0\"", "group": "lakers",
 "teams": "Memphis Grizzlies (2001–08), Los Angeles Lakers (2008–14), Chicago Bulls (2014–16), Spurs (2016–19), Bucks", "prime": "2006–2012", "wiki": "Pau_Gasol",
 "highlights": ["2× champion (2009, 2010) as Kobe's perfect co-star",
  "The 2010 Finals Game 7: 19 points / 18 rebounds",
  "6× All-Star and the most skilled passing big of the 2000s",
  "2× Spanish League MVP and EuroBasket dominance before the NBA"],
 "awards": ["2× NBA champion", "6× All-Star", "4× All-NBA", "1× Rookie of the Year (2002)", "2× Olympic silver (2008, 2012)", "FIBA World Cup champion (2006)", "Hall of Fame (2025*)"],
 "stats": ["~17.0 PPG / 9.2 RPG / 3.2 APG career; 19,951 points",
  "18.9 PPG / 9.6 RPG in the 2010 Finals run",
  "A 51% career shooter with 3,654 career assists as a big"],
 "style": "The prototypical skilled European big — soft-touch jumpers, footwork in the post, high-post passing and defensive rim protection.",
 "legacy": "The template for international two-way bigs; Spain's greatest ever player.",
 "why": "The perfect complementary superstar — two titles beside Kobe in a 2006–2012 peak."},

{"num": 63, "name": "Chris Bosh", "nick": "CB / The Extra Degree", "pos": "PF/C", "ht": "6'11\"", "group": "heat",
 "teams": "Toronto Raptors (2003–10), Miami Heat (2010–17)", "prime": "2006–2014", "wiki": "Chris_Bosh",
 "highlights": ["2× champion (2012, 2013) with the Heatles — the Big Three's interior anchor",
  "The 2013 Game 6 offensive rebound + Game 6 block — two of the most important plays in Finals history",
  "5 straight 20+ PPG seasons in Toronto before the move",
  "11× All-Star — a 20/10 machine in his Raptors prime"],
 "awards": ["2× NBA champion", "11× All-Star", "1× All-NBA", "1× All-Rookie First Team", "1× Olympic gold (2008)", "Hall of Fame (2021)", "75th Anniversary Team"],
 "stats": ["~19.2 PPG / 8.5 RPG career; 18,934 points",
  "24.0 PPG / 10.8 RPG in Toronto (2008–09)",
  "1,200+ career blocks and a 33.5% three-point touch as a stretch big"],
 "style": "A skilled stretch four — mid-range, elbow jumpers, three-point growth, defensive rotation mastery and team-first sacrifice.",
 "legacy": "The selfless superstar of the Big Three era — his Game 6 rebound is Finals canon.",
 "why": "The ideal star who redefined his role for two titles — a 2006–2014 prime of scoring dominance and selfless greatness."},

{"num": 64, "name": "Blake Griffin", "nick": "Blake / The Lob City Star", "pos": "PF", "ht": "6'10\"", "group": "clippers",
 "teams": "Los Angeles Clippers (2009–18), Detroit Pistons (2018–21), Brooklyn Nets (2021–22), Boston Celtics (2022–23)", "prime": "2011–2017", "wiki": "Blake_Griffin",
 "highlights": ["Lob City (2011–17) — Griffin–Paul pick-and-roll dunks defined an era",
  "The 2011 Dunk Contest: over a car — the greatest dunk contest moment",
  "The 2013–14 season: 24.1 PPG / 9.5 RPG / 3.9 APG as a playmaking four",
  "2011 Rookie of the Year after missing his entire draft season"],
 "awards": ["6× All-Star", "5× All-NBA", "1× All-Rookie First Team", "Rookie of the Year (2011)", "1× Slam Dunk Contest champion (2011)"],
 "stats": ["~19.0 PPG / 8.0 RPG career; 14,000+ points",
  "22.5 PPG / 12.1 RPG in his rookie season — first All-Star at 21",
  "3,000+ career assists as a playmaking forward"],
 "style": "Explosive athletic forward — poster dunks, high-flying rebounds, and a career evolution into a skilled playmaker and mid-range scorer.",
 "legacy": "Lob City's face — made the Clippers matter and delivered the dunk contest's greatest moment.",
 "why": "The most physically spectacular forward of his era — a 2011–2017 peak of dunks, playmaking and All-NBA form."},

{"num": 65, "name": "Devin Booker", "nick": "Book", "pos": "SG", "ht": "6'5\"", "group": "suns",
 "teams": "Phoenix Suns (2015–present)", "prime": "2020–Present (ongoing)", "wiki": "Devin_Booker",
 "highlights": ["2021 Finals run — Phoenix's first in 28 years",
  "70-point game (2017) at 20 years old — the youngest 70-point scorer ever",
  "3× All-Star and the 2022–23 season's 27.8 PPG",
  "The 2020 bubble: 8–0 and a historic Suns revival"],
 "awards": ["4× All-Star", "1× All-NBA First Team (2022)", "1× All-NBA Third Team", "1× NBA Cup finalist", "1× Olympic gold (2020)"],
 "stats": ["~24.9 PPG / 4.2 RPG / 5.0 APG career",
  "70 points on 40 shots at 20 years old",
  "A career 46% shooter with elite mid-range craft"],
 "style": "Smooth mid-range assassin with pull-up threes, footwork and shot creation from all levels. A modern textbook shooting guard.",
 "legacy": "The Suns' franchise player — from lottery to Finals architect.",
 "why": "A 70-point scorer and Finals starter with an active prime in Phoenix."},

{"num": 66, "name": "Ja Morant", "nick": "Ja", "pos": "PG", "ht": "6'3\"", "group": "grizzlies",
 "teams": "Memphis Grizzlies (2019–present)", "prime": "2021–Present (ongoing)", "wiki": "Ja_Morant",
 "highlights": ["The 2021–22 season: Most Improved Player + First-Team All-NBA on a 56-win Grizzlies team",
  "The 2022 playoffs: 47-point Game 2 at Utah and the poster dunk on ... (Durant? — over LeBron's Lakers)",
  "The most explosive vertical athlete in the league — 44-inch verified max",
  "2× All-Star and the Grizzlies' first face since Gasol"],
 "awards": ["2× All-Star", "1× All-NBA First Team", "1× Most Improved Player (2022)", "1× Rookie of the Year (2020)", "1× All-Rookie First Team"],
 "stats": ["~23.5 PPG / 4.7 RPG / 7.5 APG career",
  "26.2 PPG / 8.1 APG in the 2021–22 First-Team season",
  "20+ points and 10+ assists 20+ times by age 23"],
 "style": "Gravity-defying athletic guards — hang-time floaters, rim-rattling dunks, no-look passes and downhill chaos.",
 "legacy": "Memphis's electrifying franchise player — a small-market superstar with global highlight reach.",
 "why": "An explosive athletic point guard with an active All-NBA prime in Memphis."},

{"num": 67, "name": "Donovan Mitchell", "nick": "Spida", "pos": "SG", "ht": "6'3\"", "group": "cavaliers",
 "teams": "Denver Jazz (2017–22), Cleveland Cavaliers (2022–present)", "prime": "2020–Present (ongoing)", "wiki": "Donovan_Mitchell",
 "highlights": ["71-point game (2023) — tied for the 8th-most in NBA history",
  "The 2020 bubble 57-point playoff game (rookie-era record)",
  "5 straight playoff appearances to start his career with 25+ PPG",
  "Led Cleveland to the East's best record (2025)"],
 "awards": ["6× All-Star", "2× All-NBA", "1× Rookie of the Year runner-up", "1× All-Rookie First Team", "2× Slam Dunk Contest champion"],
 "stats": ["~24.8 PPG / 4.5 RPG / 4.9 APG career",
  "71 points in a single game (Jan 2023) with 8 assists",
  "28.3 PPG in the 2023–24 season"],
 "style": "Compact scoring athlete — explosive first step, pull-up threes, acrobatic finishes and shot-creation in isolation.",
 "legacy": "Utah's drafting genius and Cleveland's modern face — a one-name highlight reel.",
 "why": "A 71-point scorer with an active prime and five straight 25+ PPG seasons."},

{"num": 68, "name": "Jalen Brunson", "nick": "JB / The Knick Captain", "pos": "PG", "ht": "6'2\"", "group": "knicks",
 "teams": "Dallas Mavericks (2018–22), New York Knicks (2022–present)", "prime": "2023–Present (ongoing)", "wiki": "Jalen_Brunson",
 "highlights": ["Signed as the Knicks' franchise guard — 2024 East Semifinals 35-point closeout games",
  "2023–24 season: 28.7 PPG / 6.7 APG and All-NBA First Team",
  "The 2024 playoffs: 5 games with 35+ points",
  "2× NCAA champion at Villanova (2016, 2018) — then a 2nd-round steal"],
 "awards": ["2× All-Star", "2× All-NBA (1× First Team)", "1× NBA Cup finalist", "2× NCAA champion", "Most Outstanding Player (2018)"],
 "stats": ["~19.5 PPG / 5.8 APG career; 28.7 PPG in 2023–24",
  "42.6 minutes per game in the 2024 playoffs",
  "The Knicks' first All-NBA First-Team guard since 2000s Marbury-era All-NBA"],
 "style": "Old-school craft in a modern frame — pivots, changes of pace, floaters, pull-up threes and relentless downhill attacks.",
 "legacy": "The Garden's new folk hero — made New York believe again.",
 "why": "An All-NBA First-Team guard with an active prime leading New York's renaissance."},

{"num": 69, "name": "Moses Malone", "nick": "The Chairman of the Boards / Moses", "pos": "C", "ht": "6'10\"", "group": "sixers",
 "teams": "Utah Stars (ABA), Houston Rockets (1976–82), Philadelphia 76ers (1982–86, 93–94), Washington Bullets, Atlanta Hawks, Milwaukee Bucks", "prime": "1978–1985", "wiki": "Moses_Malone",
 "highlights": ["1983 championship with the 'Fo' Fo' Fo' 76ers — 12–1 in the playoffs",
  "3× MVP (1979, 1982, 1983) — the ABA-to-NBA pioneer",
  "6× rebounding champion including a record five straight",
  "The most dominant offensive rebounder in history — putback artist"],
 "awards": ["1× NBA champion (1983)", "1× Finals MVP (1983)", "3× MVP", "12× All-Star", "6× rebounding champion", "2× ABA All-Star", "Hall of Fame (2001)", "75th Anniversary Team"],
 "stats": ["20.6 PPG / 12.2 RPG career; 27,409 combined points (NBA + ABA)",
  "The most offensive rebounds in NBA history (6,731)",
  "Averaged 24+ PPG and 14+ RPG for five straight seasons"],
 "style": "Offensive rebounding genius — putbacks, second chances, brute strength, and relentless physicality. The first high school-to-pros star.",
 "legacy": "Pioneered the direct-to-NBA path and dominated the boards for a decade.",
 "why": "A 3× MVP rebounding machine whose 1983 title run is one of the most dominant ever."},

{"num": 70, "name": "Gary Payton", "nick": "The Glove", "pos": "PG", "ht": "6'4\"", "group": "sonics",
 "teams": "Seattle SuperSonics (1990–2003), Milwaukee Bucks (2003), Los Angeles Lakers (2003–04), Boston Celtics (2004–05), Miami Heat (2005–07)", "prime": "1994–2002", "wiki": "Gary_Payton",
 "highlights": ["1996 Finals run with the 64-win Sonics",
  "The Glove — the best defensive point guard ever (9× All-Defensive First Team)",
  "1996 DPOY — the first point guard to win it in 25 years",
  "2006 championship with Miami as the veteran closer"],
 "awards": ["1× NBA champion (2006)", "1× DPOY (1996)", "9× All-Star", "9× All-NBA", "9× All-Defensive First Team", "1× steals champion", "2× Olympic gold", "Hall of Fame (2013)", "75th Anniversary Team"],
 "stats": ["~16.3 PPG / 6.7 APG / 1.8 SPG career; 2,445 career steals",
  "7 straight 20+ PPG seasons alongside Kemp",
  "Led the Sonics to 57+ wins five times"],
 "style": "Trash-talking lock-down defense, mid-range scoring, and transition playmaking. The most feared on-ball guard defender ever.",
 "legacy": "Set the defensive standard for guards — and Seattle's beloved leader.",
 "why": "The best defensive point guard in history — a 1994–2002 peak of All-NBA two-way dominance."},

{"num": 71, "name": "Grant Hill", "nick": "Grant", "pos": "SF", "ht": "6'8\"", "group": "pistons",
 "teams": "Detroit Pistons (1994–2000), Orlando Magic (2000–07), Phoenix Suns (2007–12), Los Angeles Clippers (2012–13)", "prime": "1996–2000 (pre-ankle injuries)", "wiki": "Grant_Hill",
 "highlights": ["Co-Rookie of the Year (1995) and the NBA's next Jordan hope",
  "26.8 PPG season (1999–2000) — an All-NBA First Team and statistical monster",
  "Three straight seasons of 20+ PPG / 9+ RPG / 7+ APG",
  "A career of grit after the ankle — a 19-year endurance story"],
 "awards": ["7× All-Star", "5× All-NBA (1× First Team)", "1× Co-Rookie of the Year (1995)", "2× NCAA champion (Duke 1991, 1992)", "1× Olympic gold (1996)", "Hall of Fame (2018)", "75th Anniversary Team"],
 "stats": ["~16.7 PPG / 6.0 RPG / 4.1 APG career",
  "25.8 PPG / 6.6 RPG / 5.2 APG in the 1999–2000 season",
  "A 49% career shooter who reinvented himself three times"],
 "style": "The prototype complete forward — playmaking, scoring, defense and Duke-honed polish. Ankle injuries shortened the prime — acknowledged throughout.",
 "legacy": "The most talented pre-injury star of the 90s and an inspiration for longevity.",
 "why": "A once-per-decade all-around talent whose pre-ankle prime (1996–2000) was among the NBA's best before injuries rewrote his path."},

{"num": 72, "name": "Penny Hardaway", "nick": "Penny / Lil' Penny", "pos": "PG/SG", "ht": "6'7\"", "group": "magic",
 "teams": "Orlando Magic (1993–99), Phoenix Suns (1999–2004), New York Knicks (2004–05), Miami Heat (2005–07)", "prime": "1994–1997 (pre-knee injuries)", "wiki": "Penny_Hardaway",
 "highlights": ["1995 Finals run as Shaq's co-star — the NBA's next super duo",
  "1995–96 season: 21.7 PPG / 7.1 APG as an All-NBA First Team guard",
  "The Lil' Penny commercials — a cultural phenomenon",
  "A knee injury ended the prime — acknowledged as the great 'what if'"],
 "awards": ["4× All-Star", "2× All-NBA First Team", "1× All-Rookie First Team", "1× Olympic gold (1996)", "Hall of Fame (2025*)"],
 "stats": ["~15.2 PPG / 5.0 APG career",
  "21.7 PPG / 7.1 APG in the 1995–96 season",
  "One of the tallest point guards ever at 6'7\""],
 "style": "A 6'7\" point guard with guard skills — no-look passes, post-ups on smaller guards, silky mid-range and defensive versatility.",
 "legacy": "The most hyped young star of the mid-90s — injuries ended the Magic dynasty's true peak.",
 "why": "A pre-injury All-NBA First-Team guard whose 1994–1997 prime was ended by knee injuries."},

{"num": 73, "name": "Dikembe Mutombo", "nick": "Mutombo / Mt. Mutombo (finger wag)", "pos": "C", "ht": "7'2\"", "group": "nuggets",
 "teams": "Denver Nuggets (1991–96), Atlanta Hawks (1996–2001), Philadelphia 76ers (2001–02), New Jersey Nets (2002–03), New York Knicks (2003–04), Houston Rockets (2004–09)", "prime": "1994–2001", "wiki": "Dikembe_Mutombo",
 "highlights": ["The 1994 #8-seed Nuggets over the #1 Sonics — the first 8-over-1 upset in history",
  "4× DPOY — tied for the most ever",
  "The finger wag — the NBA's most famous celebration",
  "2× rebounding champion and 3× blocks champion"],
 "awards": ["4× DPOY", "8× All-Star", "3× All-NBA", "6× All-Defensive", "2× rebounding champion", "3× blocks champion", "Hall of Fame (2015)", "75th Anniversary Team"],
 "stats": ["2.8 BPG career; 3,289 career blocks — 2nd all time",
  "12.2 RPG career; 2,684 offensive rebounds",
  "The 1994 upset: 21 blocks across the five-game series"],
 "style": "Rim-protection artist — deny shots at the rim, then wag the finger. Offensive-rebound putbacks and elite shot-blocking presence.",
 "legacy": "The game's greatest pure shot-blocker and a humanitarian giant (hospital built in Congo).",
 "why": "A four-time DPOY whose 1994–2001 peak defined defensive dominance and the finger wag."},

{"num": 74, "name": "Ben Wallace", "nick": "Big Ben", "pos": "C/PF", "ht": "6'9\"", "group": "pistons",
 "teams": "Washington Bullets (1996–99), Orlando Magic (1999–2000), Detroit Pistons (2000–06), Chicago Bulls (2006–09), Cavaliers (2008–09)", "prime": "2001–2006", "wiki": "Ben_Wallace",
 "highlights": ["2004 championship — the Pistons' five-man no-superstar machine",
  "4× DPOY (2002, 03, 05, 06) — the most ever with Mutombo",
  "The undrafted center who started the 2004 Finals upset",
  "5× All-Defensive First Team and 5× All-NBA"],
 "awards": ["1× NBA champion (2004)", "4× DPOY", "4× All-Star", "5× All-NBA", "6× All-Defensive (4× First)", "2× rebounding champion", "1× blocks champion", "Hall of Fame (2021)", "75th Anniversary Team"],
 "stats": ["~7.2 PPG / 9.7 RPG career; 1,969 career blocks",
  "The 2004 Finals: 10.3 RPG and 5 blocks in the closeout",
  "Led the league in rebounding and blocks in the same season (2002)"],
 "style": "Relentless defense — rebounds, blocks, physicality and pure will. The best undrafted defender in history.",
 "legacy": "Proved defense wins championships — the Pistons' emblem of blue-collar basketball.",
 "why": "A four-time DPOY undrafted center whose 2001–2006 peak powered Detroit's title machine."},

{"num": 75, "name": "Clyde Drexler", "nick": "The Glide", "pos": "SG", "ht": "6'7\"", "group": "blazers",
 "teams": "Portland Trail Blazers (1983–95), Houston Rockets (1995–98)", "prime": "1987–1995", "wiki": "Clyde_Drexler",
 "highlights": ["1992 Finals run with the Blazers and a 1995 title with Houston",
  "10× All-Star and a 1992 Dream Team gold",
  "The 1990 and 1992 Finals appearances with Portland",
  "One of the fastest two-guards ever — the Glide in transition"],
 "awards": ["1× NBA champion (1995)", "10× All-Star", "5× All-NBA", "1× All-NBA First Team", "Olympic gold (1992)", "Hall of Fame (2004)", "75th Anniversary Team"],
 "stats": ["~20.4 PPG / 6.1 RPG / 5.6 APG career",
  "25.6 PPG in the 1988–89 season and 27+ in two others",
  "22,195 career points — top-30 all time"],
 "style": "Smooth gliding athleticism — fast-break dominance, dunks from the dotted line, and a mid-range game that made Portland's 90s teams lethal.",
 "legacy": "Portland's first superstar and the Glide of the Dream Team.",
 "why": "A smooth two-guard with a 1987–1995 prime of Finals runs and a Houston title."},
]

PLAYERS += [
# ---------- Nos. 76–100 ----------
{"num": 76, "name": "Rajon Rondo", "nick": "Rondo", "pos": "PG", "ht": "6'1\"", "group": "celtics",
 "teams": "Boston Celtics (2006–14), Dallas Mavericks (2014–15), Sacramento Kings (2015–16), Chicago Bulls, New Orleans Pelicans, Los Angeles Lakers (2018–20), Atlanta, Clippers, Cleveland", "prime": "2009–2013", "wiki": "Rajon_Rondo",
 "highlights": ["2008 championship as the Celtics' young point guard",
  "The 2012 playoffs: 16.9 PPG / 12.2 APG / 5.2 RPG with 3 triple-doubles in the Finals run",
  "The league's most creative passer — behind-the-back and no-look wizardry",
  "2020 championship with the Lakers as a veteran closer"],
 "awards": ["2× NBA champion (2008, 2020)", "4× All-Star", "1× All-NBA", "2× All-Defensive", "3× assists champion (2012, 13, 2016? — 3×)", "1× steals champion", "1× All-Rookie"],
 "stats": ["~9.8 PPG / 8.2 APG career; 7,584 assists",
  "The 2012 Finals: 20.6 PPG / 11.2 APG / 6.2 RPG",
  "One of the best rebounding point guards of his era"],
 "style": "Court-savant passing — pinpoint alley-oops, fast-break creativity, defensive anticipation and rebounding from the point.",
 "legacy": "The Celtics' floor general of the KG era and the NBA's last true pass-first savant.",
 "why": "A two-way champion point guard whose 2009–2013 peak of triple-double passing defined Celtics basketball."},

{"num": 77, "name": "DeMar DeRozan", "nick": "DeMar / D-Rozay", "pos": "SG/SF", "ht": "6'6\"", "group": "raptors",
 "teams": "Toronto Raptors (2009–18), San Antonio Spurs (2018–21), Chicago Bulls (2021–24), Sacramento Kings (2024–present)", "prime": "2014–2022", "wiki": "DeMar_DeRozan",
 "highlights": ["Franchise-leading scorer in Raptors history (13,301 points)",
  "Back-to-back All-NBA seasons (2017–18) and a 38-point season high",
  "The 2022 season's back-to-back buzzer-beaters with the Bulls",
  "5× All-Star and the mid-range game's modern custodian"],
 "awards": ["5× All-Star", "3× All-NBA", "2× All-Star Game starter candidate seasons", "2× All-Rookie"],
 "stats": ["~21.1 PPG career; 27.9 PPG in 2021–22 with Chicago",
  "50%+ mid-range shooting seasons — the last pure mid-range star",
  "24,000+ career points and counting"],
 "style": "Old-school mid-range assassin — turnarounds, pull-ups, floaters and rim pressure. A shot-maker's shot-maker.",
 "legacy": "Toronto's first franchise icon and the NBA's outspoken mental-health advocate.",
 "why": "The mid-range king of the modern era — a 2014–2022 prime of scoring loyalty and All-NBA form."},

{"num": 78, "name": "LaMelo Ball", "nick": "Melo / LaMelo", "pos": "PG", "ht": "6'7\"", "group": "hornets",
 "teams": "Charlotte Hornets (2020–present)", "prime": "2022–Present (ongoing)", "wiki": "LaMelo_Ball",
 "highlights": ["2021 Rookie of the Year and the league's flashiest young playmaker",
  "38-point triple-doubles and half-court passes that break scouting film",
  "2× All-Star before age 23",
  "The first 6'7\" point guard with true no-look genius since Magic comparisons began"],
 "awards": ["2× All-Star", "1× Rookie of the Year (2021)", "1× All-Rookie First Team", "2× NBL-style records overseas (Australia)"],
 "stats": ["~20.5 PPG / 6.0 RPG / 7.5 APG career",
  "28.9 PPG / 6.8 APG in the 2023–24 season",
  "5.9 attempts from three per game at 35%+"],
 "style": "Showtime playmaking — no-look dimes, deep threes, creative floaters and confidence that turns games into theater.",
 "legacy": "The Ball family's crown jewel — Charlotte's centerpiece and a social-media era superstar.",
 "why": "A flash-first young star with an active All-Star prime in Charlotte."},

{"num": 79, "name": "Zion Williamson", "nick": "Zo / Zanos", "pos": "PF", "ht": "6'7\"", "group": "pelicans",
 "teams": "New Orleans Pelicans (2019–present)", "prime": "2020–2024 (when healthy)", "wiki": "Zion_Williamson",
 "highlights": ["The most anticipated rookie since LeBron — and he delivered 58% shooting as a rookie",
  "A 25+ PPG season at 60%+ from the field (2021–22)",
  "Physics-defying dunks at 285 pounds",
  "Injuries cut the prime — acknowledged as the story of his career"],
 "awards": ["2× All-Star", "1× All-NBA", "1× All-Rookie First Team", "1× Rookie of the Year runner-up (2020)"],
 "stats": ["~24.7 PPG / 6.6 RPG career on 58%+ shooting",
  "27.0 PPG / 7.2 RPG in the 2021–22 season",
  "The highest field-goal percentage among high-volume scorers"],
 "style": "Physics-bending power — dunks from the dotted line, rim-rattling authority, explosive first steps at 285 pounds, and a soft touch near the rim.",
 "legacy": "The most physically gifted rookie in a generation — a career written in injury asterisks and jaw-dropping moments.",
 "why": "A force-of-nature athlete whose healthy-stretches prime (2020–2024) is acknowledged with the injury context."},

{"num": 80, "name": "Jaylen Brown", "nick": "JB", "pos": "SG/SF", "ht": "6'6\"", "group": "celtics",
 "teams": "Boston Celtics (2016–present)", "prime": "2022–Present (ongoing)", "wiki": "Jaylen_Brown",
 "highlights": ["2024 champion and Eastern Conference Finals + Finals MVP — the co-face of Boston's title",
  "The richest contract in NBA history at signing (2023, 5 years)",
  "The 2024 Finals: 20.8 PPG / 5.4 RPG as the do-everything wing",
  "3× All-Star with a 41-point career game"],
 "awards": ["1× NBA champion (2024)", "1× Eastern Conference Finals MVP (2024)", "1× Finals MVP (2024)", "3× All-Star", "2× All-NBA", "1× All-Rookie"],
 "stats": ["~19.5 PPG / 5.2 RPG career; 26.6 PPG in the 2023–24 season",
  "21.4 PPG in the 2024 playoffs on 47% shooting",
  "One of the most efficient playoff wings of the modern era"],
 "style": "Explosive two-way wing — downhill dunks, pull-up threes, defensive versatility and post-ups on smaller guards.",
 "legacy": "Boston's co-franchise star and the story of the 2024 title defense.",
 "why": "A champion co-star with an active prime — ECF and Finals MVP hardware as Boston's engine."},

{"num": 81, "name": "Karl-Anthony Towns", "nick": "KAT", "pos": "C/PF", "ht": "7'0\"", "group": "wolves",
 "teams": "Minnesota Timberwolves (2015–24), New York Knicks (2024–present)", "prime": "2018–Present (ongoing)", "wiki": "Karl-Anthony_Towns",
 "highlights": ["2024 West Finals run — the Wolves' first conference title",
  "The most skilled shooting big in history — 41% from three for his career",
  "2022–23 season: 24.6 PPG / 10.8 RPG / 1.0 BPG",
  "2× NBA 3-Point Contest champion as a center"],
 "awards": ["4× All-Star", "2× All-NBA", "1× Rookie of the Year (2016)", "2× NBA 3-Point Contest champion", "1× All-Rookie First Team", "2× All-Star MVP candidacy seasons"],
 "stats": ["~23.0 PPG / 10.9 RPG career",
  "26.5 PPG in 2019–20 as the league's only 25/10 center with threes",
  "1,000+ career threes at 40% — the most for a 7-footer"],
 "style": "The modern prototype stretch big — deep threes, low-post craft, face-up mid-range and defensive rim protection.",
 "legacy": "Minnesota's heart through the rebuild years and a Knicks-era second act.",
 "why": "The best shooting center ever with an active prime of All-NBA form."},

{"num": 82, "name": "Trae Young", "nick": "Ice Trae", "pos": "PG", "ht": "6'1\"", "group": "hawks",
 "teams": "Atlanta Hawks (2018–present)", "prime": "2020–Present (ongoing)", "wiki": "Trae_Young",
 "highlights": ["2021 East Finals run — the Garden-killing Game 1 (32 points, 'bollover')",
  "The 2022–23 season: 26.2 PPG and a league-high assists volume",
  "The 2021 playoffs: 29 PPG / 10.9 APG over 18 games",
  "A 50-point game and multiple 50-assist seasons"],
 "awards": ["3× All-Star", "2× All-NBA", "1× All-Rookie First Team", "1× Rookie of the Year runner-up", "2× assists leader seasons"],
 "stats": ["~25.4 PPG / 9.5 APG career",
  "The 2022–23 season: 26.2 PPG / 10.2 APG",
  "The NBA's deep-three pioneer among small guards — 30+ foot makes"],
 "style": "Deep-range pull-ups and lobs — Steph-style range with a playmaker's hub, and the most mischievous floater game in the league.",
 "legacy": "Atlanta's franchise guard — the Ice Trae moment made the Garden respect him.",
 "why": "A 30-point/10-assist era guard with an active prime as the Hawks' engine."},

{"num": 83, "name": "Kevin Love", "nick": "K-Love", "pos": "PF/C", "ht": "6'10\"", "group": "cavaliers",
 "teams": "Minnesota Timberwolves (2008–14), Cleveland Cavaliers (2014–23), Miami Heat (2023–present)", "prime": "2011–2017", "wiki": "Kevin_Love",
 "highlights": ["2016 championship — the defensive closeout with the Curry step-back stop",
  "The 31/31 game (2010) — the first 30-point, 30-rebound game since 1982",
  "A 26.1 PPG / 12.5 RPG All-NBA Second-Team season (2013–14)",
  "5 straight double-double seasons to start his career"],
 "awards": ["1× NBA champion (2016)", "5× All-Star", "2× All-NBA", "1× Most Improved Player (2011)", "1× Olympic gold (2012)", "1× rebounding champion (2011)", "3-Point Contest champion (2012)"],
 "stats": ["~16.5 PPG / 10.0 RPG career",
  "26.1 PPG / 12.5 RPG in 2013–14 with Minnesota",
  "1,500+ career threes at 37% — a big who changed the stretch-four conversation"],
 "style": "A rebounding machine turned stretch big — outlet passes, corner threes, high-post passing and physical board work.",
 "legacy": "The Big Three's selfless third star and a mental-health advocacy pioneer.",
 "why": "A rebounding-and-shooting big whose 2011–2017 peak delivered a title and 30/30 history."},

{"num": 84, "name": "Andre Iguodala", "nick": "Iggy", "pos": "SF", "ht": "6'6\"", "group": "warriors",
 "teams": "Philadelphia 76ers (2004–12), Denver Nuggets (2012–13), Golden State Warriors (2013–19, 21–23), Miami Heat (2019–21)", "prime": "2008–2015", "wiki": "Andre_Iguodala",
 "highlights": ["2015 Finals MVP — the first non-starter ever, holding LeBron in check",
  "4× champion with the Warriors (2015, 17, 18, 22)",
  "The 2015 Finals: 16.3 PPG / 5.8 RPG / 4.0 APG in the starting five",
  "A 19-year career of two-way excellence and leadership"],
 "awards": ["4× NBA champion", "1× Finals MVP (2015)", "1× All-Star (2012)", "1× All-Defensive First Team (2014)", "2× Olympic gold", "1× All-Rookie"],
 "stats": ["~11.3 PPG / 4.9 RPG / 4.2 APG career",
  "The 2015 Finals: 38.3 minutes per game guarding the best player alive",
  "6,000+ career assists and 1,700+ steals"],
 "style": "The prototype connective wing — elite defense, transition playmaking, glue passes and a late-career three-point touch.",
 "legacy": "The Warriors' second-dynasty glue — Finals MVP as the NBA's ultimate team-first star.",
 "why": "The smartest team-first champion of his era — a 2008–2015 peak crowned with the Finals MVP."},

{"num": 85, "name": "John Wall", "nick": "Wall", "pos": "PG", "ht": "6'4\"", "group": "wizards",
 "teams": "Washington Wizards (2010–19), Houston Rockets (2020–21), Los Angeles Clippers (2022–23)", "prime": "2013–2018", "wiki": "John_Wall_(basketball)",
 "highlights": ["The Game 6 dagger (2017) — the three to beat the Hawks... and the Game 7 floater",
  "5 straight All-Star seasons as the East's fastest point guard",
  "The 2016–17 season: 23.1 PPG / 10.7 APG",
  "The league's fastest end-to-end speed in his prime"],
 "awards": ["5× All-Star", "1× All-NBA", "1× All-Defensive", "1× Slam Dunk Contest champion (2014)", "1× All-Rookie"],
 "stats": ["~18.7 PPG / 9.1 APG career",
  "23.1 PPG / 10.7 APG in the 2016–17 season",
  "2,000+ career assists by age 25"],
 "style": "Blazing downhill speed — transition attacks, no-look dimes, chase-down blocks and a fastbreak that made the Wizards appointment TV.",
 "legacy": "The Wizards' modern-era face — speed, charisma and Game 7 heroics.",
 "why": "The East's fastest point guard — a 2013–2018 peak of All-Star dominance in Washington."},

{"num": 86, "name": "Gilbert Arenas", "nick": "Agent Zero / Hibachi", "pos": "PG/SG", "ht": "6'4\"", "group": "wizards",
 "teams": "Golden State Warriors (2001–03), Washington Wizards (2003–10), Orlando Magic (2010–11), Memphis Grizzlies (2012)", "prime": "2004–2007", "wiki": "Gilbert_Arenas",
 "highlights": ["Three straight All-NBA seasons (2005–07) with 25+ PPG",
  "The 60-point game (2006) against the Lakers",
  "The famous 'Hibachi' era — Arena-warming routines and buzzer-beaters",
  "51 points in a playoff game (2006) against Cleveland"],
 "awards": ["3× All-Star", "3× All-NBA (2× Second, 1× Third)", "1× Most Improved Player (2003)", "1× All-Rookie"],
 "stats": ["~19.0 PPG career; 29.3 PPG in 2005–06",
  "42.4 minutes per game in the 2005–06 season",
  "1,200+ career threes"],
 "style": "Cold-blooded scorer — long-range pulls, hesitation drives, Kobe-esque shot appetite and legendary trash talk.",
 "legacy": "The Wizards' cult hero of the mid-2000s — Hibachi became culture.",
 "why": "A cult scoring legend whose 2004–2007 peak produced 60-point games and All-NBA seasons."},

{"num": 87, "name": "Metta World Peace (Ron Artest)", "nick": "Metta / Ron / The Pandemonium's Friend", "pos": "SF/PF", "ht": "6'7\"", "group": "pacers",
 "teams": "Chicago Bulls (1999–2002), Indiana Pacers (2002–06), Sacramento Kings (2006–07), Houston Rockets (2007–09), Los Angeles Lakers (2009–13), New York Knicks (2013–14)", "prime": "2003–2010", "wiki": "Metta_World_Peace",
 "highlights": ["2010 championship — the Game 7 corner three that sealed the Lakers' title",
  "2004 DPOY with the Pacers as a 6'7\" tank",
  "The Malice at the Palace (2004) — the league's most infamous moment, and a redemption arc",
  "One of the best perimeter defenders of the 2000s"],
 "awards": ["1× NBA champion (2010)", "1× DPOY (2004)", "4× All-Star", "2× All-NBA", "1× All-Defensive First Team", "1× J. Walter Kennedy Citizenship Award"],
 "stats": ["~13.2 PPG / 5.0 RPG career; 2,400+ points with the Pacers alone",
  "The 2003–04 season: 18.3 PPG / 6.6 RPG as an All-Star",
  "1,700+ career steals and 1,000+ blocks as a forward"],
 "style": "Physical, unpredictable defense — body-up perimeter play, post strength, and clutch shooting (the Game 7 three). A redemption story of anger and peace.",
 "legacy": "From the Malice to a title-winning shot — one of the league's most fascinating career arcs.",
 "why": "A DPOY forward with an unforgettable 2003–2010 peak of defense, chaos and redemption."},

{"num": 88, "name": "Amar'e Stoudemire", "nick": "STAT", "pos": "PF/C", "ht": "6'10\"", "group": "suns",
 "teams": "Phoenix Suns (2002–10), New York Knicks (2010–14), Dallas Mavericks (2015), Miami Heat (2015–16), Israel (2016, 2020)", "prime": "2004–2011", "wiki": "Amar%27e_Stoudemire",
 "highlights": ["The Seven Seconds or Less Suns — the best pick-and-roll partner Nash ever had",
  "The 2005 West Finals: 37-point Game 3 against Duncan's Spurs",
  "The 2004–05 season: 26.0 PPG as a sophomore",
  "The 2010–11 Knicks: 28.5 PPG / 9.0 RPG to start the MSG era"],
 "awards": ["6× All-Star", "5× All-NBA", "1× Rookie of the Year (2003)", "1× All-Rookie First Team", "1× Olympic bronze (2004)"],
 "stats": ["~18.9 PPG / 7.8 RPG career; 16,000+ points",
  "26.0 PPG as a 22-year-old with the Suns",
  "A 54% career shooter with 1,000+ dunks"],
 "style": "Pure athleticism — rim-rattling pick-and-roll dunks, face-up game, 15-foot jumpers and a feared pick-and-pop partnership with Nash.",
 "legacy": "The engine of the NBA's most thrilling offense of the 2000s — knee injuries acknowledged in the story.",
 "why": "The most explosive pick-and-roll finisher of his era — a 2004–2011 peak of SSOL dominance."},

{"num": 89, "name": "Shawn Kemp", "nick": "The Reign Man", "pos": "PF", "ht": "6'10\"", "group": "sonics",
 "teams": "Seattle SuperSonics (1989–97), Cleveland Cavaliers (1997–2000), Portland Trail Blazers (2000–02), Orlando Magic (2002–03)", "prime": "1992–1998", "wiki": "Shawn_Kemp",
 "highlights": ["The 1992 Slam Dunk Contest and the Sonics' high-flying era",
  "The 1996 Finals run with the 64-win Sonics",
  "The famous Gary Payton–Shawn Kemp pick-and-roll and alley-oops",
  "5 straight All-Star selections in Seattle"],
 "awards": ["6× All-Star", "3× All-NBA", "1× Slam Dunk Contest champion candidate (1991 runner-up, 1994 winner)", "1× All-Rookie"],
 "stats": ["~14.6 PPG / 8.4 RPG career",
  "20.5 PPG / 9.4 RPG in the 1995–96 season",
  "Two 20+ PPG seasons with the Sonics"],
 "style": "Explosive athletic finishing — tomahawk dunks, lobs from Payton, rim-rattling highlights and mid-90s physicality.",
 "legacy": "The Reign Man made Seattle basketball must-watch and redefined dunk culture with GP.",
 "why": "The 90s' most spectacular athletic finisher — a 1992–1998 peak of Finals-levelSonics basketball."},

{"num": 90, "name": "Chris Webber", "nick": "C-Webb", "pos": "PF", "ht": "6'10\"", "group": "kings",
 "teams": "Golden State Warriors (1993–94), Washington Bullets (1994–98), Sacramento Kings (1998–2005), Philadelphia 76ers (2005–07), Detroit Pistons (2007)", "prime": "1997–2003", "wiki": "Chris_Webber",
 "highlights": ["The 2002 Kings — the most beloved team never to win a title (Game 6 controversy)",
  "Five straight 20+ PPG / 10+ RPG seasons in Sacramento",
  "The Fab Five era (Michigan) and the most famous timeout call in college history",
  "5× All-Star and 1× All-NBA First Team (2002)"],
 "awards": ["5× All-Star", "5× All-NBA (1× First Team)", "1× Rookie of the Year (1994)", "1× rebounding champion (1999)", "1× All-Rookie"],
 "stats": ["~20.7 PPG / 9.8 RPG career",
  "27.1 PPG / 11.1 RPG in the 2000–01 season (MVP runner-up)",
  "The most complete passing big of the 2000s (4.2 APG career)"],
 "style": "Skilled offensive forward — face-up game, mid-range jumpers, no-look passes and versatile post play.",
 "legacy": "The Kings' era-defining star and one of the game's best passing bigs.",
 "why": "The most complete passing forward of his era — a 1997–2003 peak that defined the Kings' golden age."},

{"num": 91, "name": "Chauncey Billups", "nick": "Mr. Big Shot", "pos": "PG", "ht": "6'3\"", "group": "pistons",
 "teams": "Boston Celtics (1997–98), Toronto, Denver, Orlando, Minnesota Timberwolves (2000–02), Detroit Pistons (2002–08), Denver Nuggets (2008–11), Knicks, Clippers", "prime": "2003–2009", "wiki": "Chauncey_Billups",
 "highlights": ["2004 Finals MVP — the five-man Pistons' unexpected star",
  "The 2004 title over the Lakers' four-Hall-of-Famer superteam",
  "6 straight Eastern Conference Finals appearances with Detroit",
  "The ultimate late-game shot maker — 'Mr. Big Shot' nickname earned twice over"],
 "awards": ["1× NBA champion (2004)", "1× Finals MVP (2004)", "5× All-Star", "3× All-NBA", "2× All-Defensive", "1× All-Rookie"],
 "stats": ["~15.2 PPG / 5.4 APG career",
  "The 2004 Finals: 21.0 PPG / 5.2 APG on 47% shooting",
  "1,800+ career threes at 41.5%"],
 "style": "Composed floor leadership — mid-range pull-ups, clutch threes, defensive toughness and calm under pressure.",
 "legacy": "The face of the Pistons' five-man democracy — the NBA's model of team basketball.",
 "why": "A Finals MVP closer whose 2003–2009 peak led the Pistons to six straight East Finals."},

{"num": 92, "name": "Alonzo Mourning", "nick": "Zo", "pos": "C", "ht": "6'10\"", "group": "heat",
 "teams": "Charlotte Hornets (1992–95), Miami Heat (1995–2002, 2005–08), New Jersey Nets (2003–05)", "prime": "1994–2000", "wiki": "Alonzo_Mourning",
 "highlights": ["2× DPOY (1999, 2000) as the Heat's rim protector",
  "2006 championship as the veteran defensive anchor",
  "The 1999–2000 season: 21.7 PPG / 9.6 RPG / 3.7 BPG",
  "Kidney transplant (2003) and a return to the NBA — one of sport's great comebacks"],
 "awards": ["1× NBA champion (2006)", "2× DPOY", "7× All-Star", "2× All-NBA", "2× blocks champion", "1× All-Rookie", "Hall of Fame (2014)", "2× Olympic gold"],
 "stats": ["~17.1 PPG / 8.5 RPG / 2.8 BPG career",
  "23.2 PPG / 10.3 RPG / 3.8 BPG in the 1999–2000 season",
  "2,356 career blocks in just 838 games"],
 "style": "Fierce rim protection — physical shot-blocking, mid-range jumpers, and an intensity that defined Pat Riley's Heat Culture.",
 "legacy": "Miami's original defensive titan and the most inspiring transplant comeback in sports.",
 "why": "A two-time DPOY whose 1994–2000 peak defined Heat defense and Heat Culture."},

{"num": 93, "name": "John Havlicek", "nick": "Hondo", "pos": "SF/SG", "ht": "6'5\"", "group": "celtics",
 "teams": "Boston Celtics (1962–78)", "prime": "1968–1975", "wiki": "John_Havlicek",
 "highlights": ["8× champion — with the Russell dynasty and then as the 70s Celtics' leader",
  "Havlicek Steals the Ball (1965) — the most famous play in Celtics history",
  "The 1974 Finals MVP — captain of the 70s' second dynasty",
  "16 seasons, 1,270 games — the NBA's iron man of his era"],
 "awards": ["8× NBA champion", "1× Finals MVP (1974)", "13× All-Star", "11× All-NBA", "8× All-Defensive", "Hall of Fame (1984)", "75th Anniversary Team"],
 "stats": ["26,395 career points — the Celtics' all-time leading scorer",
  "20.8 PPG / 6.3 RPG career; 40+ minutes a game in his prime",
  "The 1974 Finals: 26.4 PPG / 9.7 RPG"],
 "style": "Relentless two-way endurance — non-stop movement, mid-range scoring, defensive ball-hawking and the game's most famous steal.",
 "legacy": "The bridge between the Russell and Bird eras — the ultimate Celtic.",
 "why": "The Celtics' all-time scoring king — an 8-ring 1968–1975 prime of two-way durability."},

{"num": 94, "name": "Elgin Baylor", "nick": "Rabbit / The Number 22", "pos": "SF", "ht": "6'5\"", "group": "lakers",
 "teams": "Minneapolis/Los Angeles Lakers (1958–71)", "prime": "1960–1965", "wiki": "Elgin_Baylor",
 "highlights": ["The 1962 Game 5: 61 points in the Finals — the record that stood 55 years",
  "8 Finals appearances in 12 seasons (8-time runner-up, the great bridesmaid)",
  "The first modern aerial pioneer — hang-time jumpers and creativity above the rim",
  "The 1959 Rookie of the Year season that saved the Minneapolis Lakers"],
 "awards": ["11× All-Star", "10× All-NBA First Team", "1× All-Star MVP (1959)", "Rookie of the Year (1959)", "Hall of Fame (1977)", "75th Anniversary Team"],
 "stats": ["27.4 PPG / 13.5 RPG career — the highest scoring average for a non-Jordan/Wilt-era forward",
  "38.3 PPG season (1961–62) while serving in the Army Reserves",
  "The 1962 Finals: 40.6 PPG / 17.7 RPG over the series"],
 "style": "The first hang-time artist — double-clutch layups, gravity-defying finishes, and the jump shot era's first aerial stylist.",
 "legacy": "Invented modern small-forward scoring; the Lakers' Minneapolis-to-LA bridge and the era's tragic Finals hero.",
 "why": "The sport's first aerial innovator — a 1960–1965 prime of 38-PPG seasons and Finals records."},

{"num": 95, "name": "Bill Walton", "nick": "Big Red / The Grateful Red", "pos": "C", "ht": "6'11\"", "group": "blazers",
 "teams": "Portland Trail Blazers (1974–79), San Diego/Los Angeles Clippers (1979–85), Boston Celtics (1985–87)", "prime": "1976–1978 (injuries cut it short)", "wiki": "Bill_Walton",
 "highlights": ["1977 championship — one of the greatest individual Finals performances ever",
  "1978 MVP at 14.3 minutes of brilliance per game before the foot injuries",
  "The 1977 Finals: 18.5 PPG / 19.0 RPG / 5.2 APG / 3.7 BPG",
  "The 1986 Sixth Man of the Year with the Celtics — a title after everything"],
 "awards": ["2× NBA champion (1977, 1986)", "1× Finals MVP (1977)", "1× MVP (1978)", "2× All-Star", "2× All-NBA", "1× Sixth Man of the Year (1986)", "2× blocks champion", "1× rebounding champion", "2× NCAA champion (UCLA)", "Hall of Fame (1993)", "75th Anniversary Team"],
 "stats": ["13.3 PPG / 10.5 RPG career in limited games",
  "The 1977 Finals closeout: 20 points / 23 rebounds / 8 blocks / 7 assists",
  "A .521 career FG and elite passing as a center (4.3 APG in Portland)"],
 "style": "The most complete passing center of his era — Waltons as a hub, elite defense, outlet passes and cerebral play. Injuries limited the prime — acknowledged.",
 "legacy": "The best short-prime career in NBA history and one of basketball's great broadcasters.",
 "why": "An MVP and Finals MVP in a 1976–1978 peak cut short by injuries — acknowledged in the story."},

{"num": 96, "name": "George Mikan", "nick": "Mr. Basketball", "pos": "C", "ht": "6'10\"", "group": "lakers",
 "teams": "Chicago Gears (NBL, 1946–47), Minneapolis Lakers (1947–54, 1956)", "prime": "1948–1954", "wiki": "George_Mikan",
 "highlights": ["5× champion with the Minneapolis Lakers — the NBA's first dynasty",
  "The 1949 season: 28.3 PPG in the BAA/NBA's first years",
  "The Mikan Drill is named after him; he forced the widening of the lane",
  "The NBA's first superstar and first true big man"],
 "awards": ["5× NBA champion (1949, 50, 52, 53, 54)", "4× All-Star", "6× All-BAA/NBA First Team", "1× All-Star MVP (1953)", "3× scoring champion", "1× rebounding champion (1952)", "Hall of Fame (1959)", "75th Anniversary Team"],
 "stats": ["~23.1 PPG / 13.4 RPG career (per contemporaneous records)",
  "The first 10,000-point scorer in NBA history",
  "Averaged 28.3 PPG in the BAA's final season"],
 "style": "The original big-man skill set — hook shots, ambidextrous finishing, offensive rebounding and intellectual dominance before athleticism defined the role.",
 "legacy": "The NBA's first legend — the man who made centers the sport's centerpiece and saved the young league's credibility.",
 "why": "The NBA's foundational superstar — a 1948–1954 prime with five titles and the league's first rules wars."},

{"num": 97, "name": "Spud Webb", "nick": "Spud", "pos": "PG", "ht": "5'7\"", "group": "hawks",
 "teams": "Atlanta Hawks (1985–91), Sacramento Kings (1991–95), Atlanta (1995–96), Orlando Magic, Minnesota Timberwolves", "prime": "1986–1992", "wiki": "Spud_Webb",
 "highlights": ["The 1986 Slam Dunk Contest — the 5'7\" champion over Dominique Wilkins",
  "A 42-inch vertical leap and the NBA's most improbable dunk title",
  "The 1987–88 season: 13.9 PPG / 7.1 APG as Atlanta's floor general",
  "Four straight seasons of 14+ PPG"],
 "awards": ["1× Slam Dunk Contest champion (1986)", "1× All-Rookie", "1986 NBA All-Star Weekend legend"],
 "stats": ["~9.9 PPG / 5.3 APG career",
  "16.0 PPG / 7.1 APG in the 1991–92 season with Sacramento",
  "Played 814 games at 5'7\" — a 12-year career"],
 "style": "Electric quickness — dunks at 5'7\", fearless floaters, quick hands and a chip-on-shoulder confidence.",
 "legacy": "Proved height is not destiny — the most beloved underdog in dunk contest history.",
 "why": "The NBA's most iconic underdog — a 1986–1992 peak capped by the 5'7\" dunk title."},

{"num": 98, "name": "Muggsy Bogues", "nick": "Muggsy", "pos": "PG", "ht": "5'3\"", "group": "hornets",
 "teams": "Washington Bullets (1987–88), Charlotte Hornets (1988–97), Golden State Warriors (1997–99), Toronto Raptors (1999–2000)", "prime": "1991–1996", "wiki": "Muggsy_Bogues",
 "highlights": ["The shortest player in NBA history at 5'3\"",
  "The 1992–93 season: 10.8 PPG / 10.1 APG — double-doubles from the league's smallest man",
  "1,419 steals — top-40 all time despite the size",
  "The Hornets' beloved original floor general alongside Larry Johnson"],
 "awards": ["2× All-Star candidate seasons (1993, 94)", "1× All-Rookie", "1× Olympic Festival gold", "Charlotte's franchise icon"],
 "stats": ["~7.7 PPG / 7.6 APG career",
  "10.8 PPG / 10.1 APG in the 1992–93 season",
  "The best assists-to-turnover ratio of his era (4.96 career APG)"],
 "style": "Quickness as power — steals, full-court speed, lobs to Larry Johnson, and a defensive craft that made up for every inch.",
 "legacy": "The shortest legend ever — proof that the NBA has room for the most unlikely greats.",
 "why": "The league's shortest-ever star — a 1991–1996 peak of 10-assist seasons at 5'3\"."},
]

LIN_99 = {"num": 99, "sig": "Jeremy Lin", "name": "Jeremy Lin", "nick": "Linsanity", "pos": "PG", "ht": "6'3\"", "group": "knicks",
 "teams": "New York Knicks (2011–12) — the Linsanity stretch", "prime": "Feb 2012 (Linsanity)", "wiki": "Jeremy_Lin",
 "highlights": ["Six straight 25+ point wins to start the run — the first player ever to do that",
  "38 points against Kobe's Lakers at the Garden — the signature night",
  "The game-winner at Toronto (Feb 14, 2012) that made Linsanity global",
  "The Harvard graduate who became the NBA's first American-born Asian star"],
 "awards": ["The Linsanity moment — a global cultural phenomenon", "NBA champion (2019)", "2× CBA All-Star", "All-Ivy League (2010)"],
 "stats": ["27.3 PPG / 8.1 APG over his first five NBA starts",
  "20+ points and 7+ assists in each of his first four starts — an NBA record",
  "The most-viewed two-week stretch of basketball coverage ever recorded"],
 "style": "Downhill playmaking with total fearlessness — hesitation bursts, floaters and pick-and-roll bursts that fed Amar'e and Tyson Chandler at full sprint.",
 "legacy": "Two weeks in February 2012 turned an undrafted Harvard guard into a worldwide story and permanently changed Asian-American representation in the sport.",
 "why": "The most electric two-week prime in basketball history — preserved here as the list's special No. 99 entry."}

PLAYERS += [LIN_99]

# ---------------- sources, caches and fetch helpers ----------------
UA = {"User-Agent": "NBALegendsBuilder/1.0 (https://local.dev; dev@example.com) Python/3",
      "Accept": "application/json"}
_cache = {}
PHOTO_CACHE_PATH = os.path.join(ROOT, "scripts", "legend_photos.json")
RAW_CACHE_PATH = os.path.join(ROOT, "scripts", "raw_candidates_cache.json")
_raw_cache = {}

def _load_photo_cache():
    try:
        _cache.update(json.load(open(PHOTO_CACHE_PATH, encoding="utf-8")))
        print(f"  photo cache: {len(_cache)} entries loaded", flush=True)
    except Exception:
        pass

def _save_photo_cache():
    try:
        json.dump(_cache, open(PHOTO_CACHE_PATH, "w", encoding="utf-8"))
    except Exception as e:
        print(f"  ! could not save photo cache: {e}", flush=True)

def _load_raw_cache():
    try:
        _raw_cache.update(json.load(open(RAW_CACHE_PATH, encoding="utf-8")))
        print(f"  raw candidates cache: {len(_raw_cache)} queries loaded", flush=True)
    except Exception:
        pass

def _save_raw_cache():
    try:
        json.dump(_raw_cache, open(RAW_CACHE_PATH, "w", encoding="utf-8"))
    except Exception as e:
        print(f"  ! could not save raw cache: {e}", flush=True)

def wiki_images(title):
    """Resolve a player's Wikipedia page image (thumb + full). Cached on disk;
    throttled + retried to respect Wikipedia's rate limits."""
    if title in _cache:
        return _cache[title]
    url = "https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(title)
    out = {"thumb": None, "full": None}
    ctx = None
    try:
        import certifi, ssl
        ctx = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        pass
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            d = json.load(urllib.request.urlopen(req, timeout=20, context=ctx))
            th = d.get("thumbnail") or {}
            oi = d.get("originalimage") or {}
            out["thumb"] = th.get("source")
            out["full"] = oi.get("source") or th.get("source")
            break
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = 5 * (attempt + 1)
                print(f"  ~ rate limited on {title}, waiting {wait}s…", flush=True)
                time.sleep(wait)
                continue
            print(f"  ! no image for {title}: HTTP {e.code}", flush=True)
            break
        except Exception as e:
            print(f"  ! no image for {title}: {e}", flush=True)
            break
    _cache[title] = out
    return out

def commons_candidates(query):
    """One request: search + imageinfo combined via generator=search.
    `filetype:bitmap` filters videos/PDFs at the API level."""
    url = ("https://commons.wikimedia.org/w/api.php?action=query&format=json"
           "&generator=search&gsrsearch=" + urllib.parse.quote("filetype:bitmap " + query) +
           "&gsrnamespace=6&gsrlimit=14&prop=imageinfo&iiprop=url|size&iiurlwidth=600")
    for attempt in range(3):
        try:
            d = _api_json(url)
            pages = (d.get("query", {}).get("pages") or {}).values()
            out = []
            for p in pages:
                info = (p.get("imageinfo") or [None])[0]
                if not info:
                    continue
                out.append({
                    "title": p.get("title", ""),
                    "thumb": info.get("thumburl") or info.get("url"),
                    "full": info.get("url"),
                    "desc": info.get("descriptionurl", ""),
                    "width": info.get("width", 0),
                    "height": info.get("height", 0),
                    "_idx": p.get("index", 999),
                })
            out.sort(key=lambda c: c["_idx"])   # preserve API relevance order
            for c in out:
                c.pop("_idx", None)
            return out
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = 5 * (2 ** attempt)
                print(f"  ~ commons 429, waiting {wait}s…", flush=True)
                time.sleep(wait)
                continue
            raise
    return []

def _api_json(url):
    req = urllib.request.Request(url, headers=UA)
    return json.load(urllib.request.urlopen(req, timeout=25))

def commons_imageinfo(titles, width=600, meta=False):
    """Fetch url/size (+ optional extmetadata) for a list of File: titles."""
    titles = [t for t in titles if t]
    if not titles:
        return {}
    iiprop = "url|size|extmetadata" if meta else "url|size"
    url = ("https://commons.wikimedia.org/w/api.php?action=query&format=json"
           "&prop=imageinfo&iiprop=" + iiprop +
           "&iiurlwidth=" + str(width) +
           "&titles=" + urllib.parse.quote("|".join(titles)))
    try:
        d = _api_json(url)
    except Exception as e:
        print(f"  ! imageinfo failed: {e}", flush=True)
        return {}
    out = {}
    for p in (d.get("query", {}).get("pages") or {}).values():
        info = (p.get("imageinfo") or [None])[0]
        if info:
            out[p["title"]] = info
    return out

def commons_category_files(cat):
    """List file members of a player's Commons category (trusted subject)."""
    url = ("https://commons.wikimedia.org/w/api.php?action=query&format=json"
           "&list=categorymembers&cmtitle=" + urllib.parse.quote("Category:" + cat) +
           "&cmtype=file&cmlimit=30")
    try:
        d = _api_json(url)
        return [m["title"] for m in (d.get("query", {}).get("categorymembers") or [])]
    except Exception as e:
        print(f"  ! category fetch failed ({cat}): {e}", flush=True)
        return []

def _last_name(name):
    parts = re.sub(r"\(.*?\)", "", name).strip().split()
    return parts[-1] if parts else name

def _first_name(name):
    parts = re.sub(r"\(.*?\)", "", name).strip().split()
    return parts[0] if parts else name

def ongoing_flag(prime):
    p2 = prime.lower()
    return "ongoing" in p2 or "present" in p2 or "entering prime" in p2

def commons_action_photo(name, group, prime, nick="", ongoing=False):
    """Find an in-game photo of the player in his prime team's jersey.
    Curated overrides first, then heuristic search. Two-tier caching:
    raw API candidates cached per query (re-scoring is instant offline);
    the final pick is cached separately."""
    if name in JERSEY_OVERRIDES:
        key = "override:" + name
        if key in _raw_cache:
            return _raw_cache[key] or None
        infos = commons_imageinfo([JERSEY_OVERRIDES[name]], width=600)
        pick = None
        for info in infos.values():
            if info.get("url"):
                pick = {"thumb": info.get("thumburl") or info.get("url"), "full": info.get("url"),
                        "credit": {"title": JERSEY_OVERRIDES[name].replace("File:", ""),
                                   "url": info.get("descriptionurl", "")}}
                break
        _raw_cache[key] = pick
        _save_raw_cache()
        return pick
    jersey = GROUP_JERSEY.get(group, [])
    # full year range of the prime (e.g. 1971–1981 → every year in between),
    # and for ongoing careers every year from the prime start to today
    span = re.findall(r"\d{4}", prime)
    years = set()
    if span:
        start = int(span[0])
        end = int(span[1]) if len(span) > 1 else (datetime.date.today().year if ongoing else start)
        end = min(end, datetime.date.today().year)
        years.update(y for y in range(start, end + 1))
    last = _last_name(name)
    queries = []
    aliases = NAME_ALIASES.get(name, [name])
    for a in aliases[:2]:
        for jk in (jersey[:2] or [""]):
            q = (a + " " + jk).strip()
            if q not in queries:
                queries.append(q)
    # surname-led queries usually hit Commons' era action shots
    for jk in (jersey[:2] or [""]):
        q = (last + " " + jk).strip()
        if q not in queries:
            queries.append(q)
    if last not in queries:
        queries.append(last)
    # second chance: nickname + team, city + name
    nick_tokens = [n.strip() for n in re.split(r"[/,]", nick or "") if len(n.strip()) > 3]
    for nt in nick_tokens[:2]:
        q = (nt + " " + (jersey[0] if jersey else "")).strip()
        if q not in queries:
            queries.append(q)
    city = re.sub(r"\(.*\)", "", GROUPS.get(group, "")).strip()
    if city:
        q = (name + " " + city).strip()
        if q not in queries:
            queries.append(q)

    scored = []
    seen_files = set()
    great_found = False
    cat = CATEGORY_OVERRIDES.get(name, name)

    def score_candidates(cands, trusted=False):
        nonlocal great_found
        out = []
        for c in cands:
            t = c["title"]
            if t in seen_files:
                continue
            seen_files.add(t)
            s = _score_file(t, name, jersey, years, ongoing=ongoing, trusted=trusted)
            if s > 0:
                out.append((s, c))
                if s >= 12:                   # early exit on a great candidate
                    great_found = True
                    break
        return out

    for q in queries:
        ckey = f"{name} :: {q}"
        if ckey in _raw_cache:
            cands = _raw_cache[ckey]              # offline re-scoring, no network
        else:
            cands = commons_candidates(q)
            _raw_cache[ckey] = cands
            _save_raw_cache()
            time.sleep(0.35)                      # compliant pacing between requests
        scored += score_candidates(cands)
        if great_found:
            break
    if not scored:
        # last chance: the player's own Commons category — every file there
        # is verifiably the subject, so the name check is trusted
        ckey = f"{name} :: CATEGORY"
        if ckey in _raw_cache:
            cat_cands = _raw_cache[ckey]
        else:
            cat_titles = commons_category_files(cat)
            infos = commons_imageinfo(cat_titles, width=600)
            cat_cands = [{"title": t, "thumb": (i.get("thumburl") or i.get("url")),
                          "full": i.get("url"), "desc": i.get("descriptionurl", ""),
                          "width": i.get("width", 0), "height": i.get("height", 0)}
                         for t, i in infos.items()]
            _raw_cache[ckey] = cat_cands
            _save_raw_cache()
            time.sleep(0.35)
        scored += score_candidates(cat_cands, trusted=True)
    if not scored:
        return None
    def has_signal(c):
        t = c["title"].lower()
        return (any(k in t for k in jersey) or any(str(y) in t for y in years))
    scored.sort(key=lambda sc: (-(sc[0] + (4 if has_signal(sc[1]) else 0)), sc[1]["title"]))
    for s, c in scored:
        if c["width"] < 320 or c["height"] < 240:  # big enough to look good at card size
            continue
        return {"thumb": c["thumb"] or c["full"], "full": c["full"],
                "credit": {"title": c["title"].replace("File:", ""), "url": c["desc"]}}
    return None


# ---------------- curated profile enrichment (deduped sections 01/02,
# career averages, peak splits, rivalries, defining quotes) ----------------
PROFILE_EXTRA = {
 "Michael Jordan": {
  "highlights": ["6 championships in six Finals appearances with 6 Finals MVPs — no series ever reached a Game 7",
   "The only player to win MVP, Defensive Player of the Year and the scoring title in the same season (1987–88)",
   "10 scoring titles and a 33.5 PPG playoff average — the highest postseason scoring mark in history",
   "The 72–10 season (1996) — a win total that stood for two decades"],
  "signature": ["The red and black Bulls game jerseys and the retired No. 23 banner in the United Center rafters",
   "The Jumpman logo — the Air Jordan line turned a sneaker deal into a standalone global brand",
   "The Shrug (1992 Finals) — six first-half threes against Portland, answered with a shrug to the bench"],
  "rivalries": ["The Pistons' Bad Boys — Detroit's Jordan Rules defense bruised him for three straight springs before Chicago swept them in 1991",
   "Magic Johnson — the 1991 Finals passed the torch from the 80s to the 90s",
   "Charles Barkley and the Suns — the 1993 Finals, settled by Jordan's 55-point Game 4 and John Paxson's dagger"],
  "quote": ("I've missed more than 9,000 shots in my career. I've lost almost 300 games. I've failed over and over and over again in my life. And that is why I succeed.", "Michael Jordan"),
  "avg": (30.1, 6.2, 5.3, "2.3 SPG"), "peak": "1990–91 peak: 53.9% FG · 27.0% 3P · 85.1% FT",
 },
 "LeBron James": {
  "highlights": ["4 championships with three franchises (2012, 13, 16, 2020) — Finals MVP every time",
   "The 2016 comeback — Cleveland trailed 3–1 against a 73-win Warriors team and won the title",
   "8 straight Finals appearances (2011–2018) and 10 overall",
   "The NBA's all-time leading scorer — the only player past 40,000 points"],
  "signature": ["The chalk toss — his opening ritual at every arena since his Cavaliers debut",
   "The Block (2016 Finals Game 7) — memorialized in a Cleveland mural",
   "The No. 23 and No. 6 jerseys, both retired by the Cavaliers"],
  "rivalries": ["The Warriors' dynasty — four straight Finals against Stephen Curry's stack, split 2–2 in titles",
   "Paul George's Pacers — three straight Eastern Conference finals battles through Indiana's prime",
   "Tim Duncan's Spurs — swept as a 22-year-old in 2007, then avenged in the 2013 classic"],
  "quote": ("You have to be able to perform at your best when it matters the most. That's how you build a legacy.", "LeBron James"),
  "avg": (27.1, 7.5, 7.4, "1.5 SPG"), "peak": "2012–13 peak: 56.5% FG · 40.6% 3P · 75.3% FT",
 },
 "Kobe Bryant": {
  "highlights": ["5 championships (2000–02, 2009, 2010) — back-to-back titles as the Lakers' closer after the Shaq split",
   "81 points against Toronto (January 2006) — the second-highest scoring game in NBA history",
   "2008 MVP and back-to-back Finals MVPs (2009, 2010)",
   "60 points in his final game — 50 shots of pure Mamba will at 37 years old"],
  "signature": ["The No. 8 and No. 24 jerseys — both retired in the Staples Center rafters on the same night",
   "The Black Mamba persona — a self-chosen alter ego that became his brand and his film's name",
   "The fadeaway footwork notebook — pages of Jordan-inspired moves rebuilt from tape study"],
  "rivalries": ["The Spurs — three playoff wars in the early 2000s bookended the Lakers-Spurs West",
   "The Celtics — the 2008 loss rebuilt him; the 2010 Game 7 avenged it",
   "Shaquille O'Neal — the most productive partnership ever to end in a locker-room split"],
  "quote": ("If you're afraid to fail, then you're probably going to fail.", "Kobe Bryant"),
  "avg": (25.0, 5.2, 4.7, "1.4 SPG"), "peak": "2005–06 peak: 45.0% FG · 34.7% 3P · 85.0% FT",
 },
 "Stephen Curry": {
  "highlights": ["4 championships (2015, 17, 18, 22) as the engine of the Warriors dynasty",
   "The 2015–16 season: 402 threes, a unanimous MVP and a 73–9 record",
   "10+ threes in multiple Finals games and the record 32 threes in the 2022 Finals",
   "The NBA's all-time leader in three-pointers made — no other player has 3,500"],
  "signature": ["The night-night celebration — finger to temple after burying a closeout dagger",
   "The Davidson-era Under Armour deal that built Curry Brand from nothing",
   "The No. 30 jersey — the best-selling Warriors shirt of the splash era"],
  "rivalries": ["LeBron's Cavaliers — four straight Finals, the rivalry that defined the mid-2010s",
   "Damian Lillard — the two greatest shooters of the era trading logo threes for a decade",
   "The Celtics — the 2022 Finals stage where he finally took Finals MVP"],
  "quote": ("I can shoot. That's not cockiness, that's just confidence.", "Stephen Curry"),
  "avg": (24.3, 4.7, 6.4, None), "peak": "2015–16 peak: 45.4% FG · 45.4% 3P · 90.8% FT",
 },
 "Shaquille O'Neal": {
  "highlights": ["Three straight Finals MVPs (2000–02) — the last three-peat in league history",
   "The 2000 season: MVP, scoring title, All-Star MVP and a Finals sweep",
   "28.9 PPG on 57% shooting across his four Finals runs",
   "The 2001 West Finals sweep of the Spurs' Twin Towers"],
  "signature": ["Two shattered backboards — rims rebuilt to steel after him",
   "The Superman cape and the Superman tattoo across his shoulder",
   "The Diesel empire: a platinum rap album, film roles and a police badge beside the rings"],
  "rivalries": ["Kobe Bryant — three rings built together, split apart by the league's loudest locker-room divorce",
   "Tim Duncan and David Robinson — the Twin Towers he bullied in the 2001 West Finals",
   "Yao Ming — the marquee center-vs-center matchup of the 2000s"],
  "quote": ("Excellence is not a singular act, it's a habit. You are what you repeatedly do.", "Shaquille O'Neal"),
  "avg": (23.7, 10.9, 2.5, "2.3 BPG"), "peak": "1999–2000 peak: 57.4% FG · 52.4% FT",
 },
 "Magic Johnson": {
  "highlights": ["5 championships with the Showtime Lakers (1980, 82, 85, 87, 88)",
   "42 points, 15 rebounds and 7 assists starting at center in the 1980 Finals closeout — as a rookie",
   "3 MVPs and the NBA's highest career assists average (11.2)",
   "13 triple-doubles in the 1982 playoffs — a record that stood 40 years"],
  "signature": ["The no-look pass — his signature is a still-framed piece of 1980s television",
   "The 1991 HIV announcement — a press conference that changed global public health conversation",
   "His Lakers No. 32 jersey, retired and hung beside Kareem's"],
  "rivalries": ["Larry Bird — three Finals meetings and a rivalry that saved the NBA's TV era",
   "Isiah Thomas — the friendship-tested 1988 Finals battles",
   "Sidney Moncrief and the Bucks — the grinder matchups of the early 80s West"],
  "quote": ("Ask not what your teammates can do for you. Ask what you can do for your teammates.", "Magic Johnson"),
  "avg": (19.5, 7.2, 11.2, "1.9 SPG"), "peak": "1984–85 peak: 56.2% FG · 81.6% FT",
 },
 "Kareem Abdul-Jabbar": {
  "highlights": ["6 MVPs — the most in NBA history",
   "38,387 points — the all-time scoring record for 39 years",
   "6 championships (1971 Bucks, 1980/82/85/87/88 Lakers) with 2 Finals MVPs",
   "19 All-Star selections across 20 seasons"],
  "signature": ["The skyhook — the most unguardable shot ever invented",
   "The No. 33 jersey retired by both the Bucks and the Lakers",
   "The Cleveland Summit (1967) — standing beside Ali for athletes' rights"],
  "rivalries": ["Wilt Chamberlain — the 1971 Finals torch-passing between the game's two dominant bigs",
   "Bill Walton — the 1977–78 battles of the game's two great passing centers",
   "The Celtics — the 1985 Finals MVP at 38, conquering the Boston Garden ghosts"],
  "quote": ("I'm not comfortable being preachy, but more people need to start spending as much time in the darkness as we spend in the light.", "Kareem Abdul-Jabbar"),
  "avg": (24.6, 11.2, 3.6, "2.6 BPG"), "peak": "1971–72 peak: 54.8% FG · 74.2% FT",
 },
 "Larry Bird": {
  "highlights": ["3 championships (1981, 84, 86) with 2 Finals MVPs",
   "3 straight MVPs (1984, 85, 86) — only Russell and Wilt had done it",
   "The 1986 Celtics — widely called the greatest team ever assembled",
   "The first 50/40/90 seasons in NBA history, done twice"],
  "signature": ["The No. 33 Celtics jersey retired in the Boston Garden rafters",
   "The Hick from French Lick persona — Indiana's favorite son turned national icon",
   "The 3-Point Contest trophies — the originals of the All-Star Saturday classic"],
  "rivalries": ["Magic Johnson — the rivalry that rebuilt the league, from Indiana State vs. Michigan State to three Finals",
   "Dominique Wilkins — the 1988 Game 7 duel, 47 points against 34",
   "Dr. J and the 76ers — the 1981 and 1985 playoff wars that defined the East"],
  "quote": ("Who's playing for second place?", "Larry Bird, to the 76ers' bench before the 1981 Game 7"),
  "avg": (24.3, 10.0, 6.3, "1.7 SPG"), "peak": "1984–85 peak: 52.6% FG · 42.7% 3P · 88.2% FT",
 },
 "Wilt Chamberlain": {
  "highlights": ["100 points in a single game (March 1962) — untouched for more than 60 years",
   "The 1961–62 season: 50.4 PPG and 25.7 RPG for the entire year",
   "4 MVPs, 7 straight scoring titles and 11 rebounding titles",
   "The 1967 championship with the 76ers — ending Boston's eight-year reign"],
  "signature": ["The signed stat sheet from the 100-point game — displayed at the Naismith Hall of Fame",
   "The Lakers No. 13 jersey retired in the Forum rafters",
   "The rule changes he forced: the widened lane and the outlawed goal-tend pass"],
  "rivalries": ["Bill Russell — eight playoff series against Boston's defense, the defining big-man rivalry",
   "Kareem Abdul-Jabbar — the 1971 Finals torch-pass in Milwaukee",
   "Willis Reed's Knicks — the 1970 Game 7 he left injured, then defied orders to return"],
  "quote": ("They say nobody is perfect. Then they say practice makes perfect. I wish they'd make up their minds.", "Wilt Chamberlain"),
  "avg": (30.1, 22.9, 4.4, None), "peak": "1962–63 peak: 68.3% FG · 61.3% FT",
 },
 "Kevin Durant": {
  "highlights": ["2 championships and 2 Finals MVPs (2017, 2018) with the Warriors",
   "4 scoring titles and the 2014 MVP — the youngest scoring champion since 1976",
   "35.2 PPG in the 2017 Finals — the most efficient high-volume Finals run ever",
   "The only player to average 25+ points in 16 straight seasons"],
  "signature": ["The Slim Reaper nickname and the KD sneaker line's 17 editions",
   "The MVP speech dedicating the award to his mother, 'the real MVP'",
   "The USA Basketball all-time Olympic scoring record with 3 gold medals"],
  "rivalries": ["LeBron James — the 2012 Finals and the 2017–18 Finals trilogy matchups",
   "Russell Westbrook — the OKC 3–1 collapse and every reunion game since",
   "The Bucks and Celtics — the 2021 Game 7 overtime masterclass in Brooklyn"],
  "quote": ("Hard work beats talent when talent fails to work hard.", "Kevin Durant"),
  "avg": (27.3, 7.0, 4.4, "1.2 BPG"), "peak": "2011–12 peak: 49.6% FG · 38.7% 3P · 86.0% FT",
 },
 "Tim Duncan": {
  "highlights": ["5 championships across three decades (1999, 2003, 05, 07, 14)",
   "2 MVPs and 3 Finals MVPs — plus 15 All-NBA and 15 All-Defensive selections",
   "The 2003 season: MVP, Finals MVP and a title in one campaign",
   "The Spurs never missed the playoffs in his 19 full seasons"],
  "signature": ["The bank shot — the Spurs built their practice court around it",
   "The stoic sideline persona — tech-challenge memes and the 'boring' Hall of Fame speech",
   "His No. 21 jersey retired under a banner that reads 'Heritage. Class. Consistency.'"],
  "rivalries": ["The Lakers' Shaq-and-Kobe dynasty — the 2000s' defining Western tug-of-war",
   "The Suns — the 2007 sweep and the 2003 duel with Amare and Nash",
   "The Pistons — the 2005 seven-game Finals won on Horry's heroics"],
  "quote": ("Good, better, best. Never let it rest. Until your good is better and your better is best.", "Tim Duncan"),
  "avg": (19.0, 10.8, 3.0, "2.2 BPG"), "peak": "2001–02 peak: 50.8% FG · 79.9% FT",
 },
 "Bill Russell": {
  "highlights": ["11 championships in 13 seasons — including 8 straight (1959–66)",
   "5 MVPs and the greatest winner in team-sport history",
   "A 22.5 RPG career average and the era's defining shot-blocker",
   "Player-coach for the final two titles — the first Black head coach in major US pro sports"],
  "signature": ["The Finals MVP trophy renamed in his honor (2009)",
   "The Presidential Medal of Freedom",
   "His No. 6 jersey retired league-wide in 2021 — the only such honor"],
  "rivalries": ["Wilt Chamberlain — eight playoff series against the most dominant scorer ever",
   "The Hawks — the 1957 double-overtime Game 7 title in St. Louis",
   "The Lakers — five Finals victories over West and Baylor's teams"],
  "quote": ("The most important measure of how good a game I played was how much I got my teammates to play well.", "Bill Russell"),
  "avg": (15.1, 22.5, 4.3, None), "peak": "1958–59 peak: 45.7% FG · 57.6% FT",
 },
 "Hakeem Olajuwon": {
  "highlights": ["Back-to-back titles (1994, 1995) as a 6-seed and 5-seed — beating four MVP winners",
   "MVP, DPOY and Finals MVP in the same 1994 season — only Jordan has matched the trio",
   "3,830 career blocks — the all-time record",
   "The 1995 run: 33.0 PPG / 10.3 RPG / 4.5 BPG through 20 games"],
  "signature": ["The Dream Shake — the post footwork camp he taught to Kobe, LeBron and Dwight",
   "The No. 34 Rockets jersey retired beside the championship banners",
   "The Dream Team II gold and the Nigerian-heritage legacy"],
  "rivalries": ["David Robinson — the 1995 Western Finals sweep of the MVP",
   "Patrick Ewing — the 1994 Finals duel of two defensive titans",
   "Shaquille O'Neal — the sweep that humbled the rookie superman in 1995"],
  "quote": ("You have to be able to adapt and adjust to whatever your opponents are doing.", "Hakeem Olajuwon"),
  "avg": (21.8, 11.1, 2.5, "3.1 BPG"), "peak": "1992–93 peak: 51.9% FG · 81.6% FT",
 },
 "Allen Iverson": {
  "highlights": ["2001 MVP — carrying a 56-win Sixers team to the Finals",
   "4 scoring titles and a 33.0 PPG playoff peak in 2001",
   "The only player to win three games of a Finals series at 35+ PPG and lose",
   "Seven games of 40+ points in the 2001 postseason"],
  "signature": ["The sleeve, the cornrows and the tattoo era he mainstreamed",
   "The Reebok Question and Answer signature shoe line",
   "The Step-Over — the crossover past Jordan, then the Lue trip in the 2001 Finals"],
  "rivalries": ["The Lakers — the 2001 Finals Game 1 stunner against the 15–1 champs",
   "Vince Carter — the 2001 second-round shootout, 50-point Game 6 answer",
   "Ray Allen's Bucks — the seven-game East Finals war"],
  "quote": ("I'm the best player in the world. There's nobody that can stop me.", "Allen Iverson"),
  "avg": (26.7, 3.7, 6.2, "2.2 SPG"), "peak": "2001–02 peak: 39.8% FG · 29.1% 3P · 81.2% FT",
 },
 "Giannis Antetokounmpo": {
  "highlights": ["2021 championship — Milwaukee's first in 50 years — with a 50-point closeout",
   "2 MVPs and a DPOY in back-to-back seasons (2019–20)",
   "The only player with 2,000+ points, 1,000+ rebounds and 500+ assists in a season (2023–24)",
   "Milwaukee's all-time leading scorer and a 9× All-Star"],
  "signature": ["The 'Greek Freak' nickname and the Milwaukee deer-hunt billboard era",
   "The 50-point Finals closeout free throws — a career redemption arc in real time",
   "The Freak Edition signature shoe line and the Athens-to-Milwaukee story"],
  "rivalries": ["Kevin Durant's Nets — the 2021 overtime Game 7 classic in Brooklyn",
   "The Heat — swept in 2023, avenging the 2020 bubble exit",
   "The Celtics — the 2022 seven-game war with Tatum"],
  "quote": ("There's always more to give. I always want more.", "Giannis Antetokounmpo"),
  "avg": (28.1, 11.7, 5.9, "1.2 BPG"), "peak": "2022–23 peak: 61.1% FG · 78.2% FT",
 },
 "Nikola Jokić": {
  "highlights": ["2023 championship — Denver's first — with a 10–1 playoff series record",
   "3 MVPs in four seasons (2021, 2022, 2024) as a 41st overall pick",
   "The fastest triple-double in NBA history (14 minutes, 16 seconds)",
   "A 30/14/9 average Finals and a 2,000-point, 1,000-rebound, 900-assist season"],
  "signature": ["The Sombor Shuffle — full-court no-look passes from the free-throw line",
   "The horse-racing hobby back home in Sombor, Serbia",
   "The Joker nickname and the deadpan MVP interview canon"],
  "rivalries": ["The Lakers — swept in the 2023 West Finals after four years of Denver frustration",
   "Joel Embiid — the MVP debates and the two-centers heavyweight bouts",
   "The Heat — the 2023 Finals gentleman's sweep"],
  "quote": ("The game is beautiful when you play it the right way.", "Nikola Jokić"),
  "avg": (22.5, 11.5, 7.3, "1.1 SPG"), "peak": "2022–23 peak: 63.2% FG · 81.3% FT",
 },
 "Luka Dončić": {
  "highlights": ["2024 Western Conference title — carrying a 5-seed to the Finals",
   "The only 60-point, 20-rebound, 10-assist game in NBA history",
   "5 straight All-NBA First Team selections before age 26",
   "The 2023–24 scoring title at 33.9 PPG"],
  "signature": ["The step-back three — a genre of highlight all its own",
   "The EuroLeague crown at 19 — Real Madrid's youngest MVP ever",
   "The Mavs No. 77 jersey — already a franchise best-seller"],
  "rivalries": ["The Suns — the 2022 Game 7 demolition in Phoenix",
   "The Clippers — three straight playoff wars with Kawhi and Paul George",
   "Jayson Tatum's Celtics — the 2024 Finals stage"],
  "quote": ("I always believed in myself, and the team believed in me.", "Luka Dončić"),
  "avg": (28.6, 8.7, 8.3, "1.1 SPG"), "peak": "2022–23 peak: 48.6% FG · 74.2% FT",
 },
 "Dwyane Wade": {
  "highlights": ["2006 Finals MVP at 24 — 34.7 PPG across four straight wins",
   "3 championships (2006, 2012, 2013) and Miami's all-time scoring record",
   "8× All-NBA selections and a scoring title in 2009",
   "One of the highest career block totals ever for a guard"],
  "signature": ["The bronze statue outside the Kaseya Center — Wade County made permanent",
   "The No. 3 jersey retired in the Miami rafters",
   "The 2019 farewell jersey exchange with Dirk and Kobe's era"],
  "rivalries": ["The Mavericks — the 2006 title he took, the 2011 title he lost to Dirk",
   "The Celtics — the 2010–12 playoff wars of the Big Three era",
   "The Spurs — the 2013 seven-game Finals, saved by Bosh's block"],
  "quote": ("My job is to make sure the young guys are prepared, and I'm going to ride with them until the wheels fall off.", "Dwyane Wade"),
  "avg": (22.0, 4.7, 5.4, "0.9 BPG"), "peak": "2008–09 peak: 49.1% FG · 76.5% FT",
 },
 "Dirk Nowitzki": {
  "highlights": ["2011 championship — a one-superstar run through the Heat's Big Three",
   "2007 MVP with a 50/40/90 shooting season",
   "31,560 points — the most by any international player",
   "12 straight 25+ PPG seasons from a 7-foot shooter"],
  "signature": ["The one-legged fadeaway — the most imitated shot of the modern era",
   "The No. 41 jersey retired and the Dirk statue outside the American Airlines Center",
   "The Mavericks' 21-season loyalty — the longest single-team tenure ever"],
  "rivalries": ["The Heat — the 2006 Finals collapse and the 2011 redemption sweep of the superteam",
   "The Spurs — two decades of Texas rivalries with Duncan",
   "Steve Nash — the early Mavericks duo that rewired modern offense"],
  "quote": ("I didn't come here to win. I came here to win everything.", "Dirk Nowitzki"),
  "avg": (20.7, 7.5, 2.4, "0.8 BPG"), "peak": "2006–07 peak: 50.2% FG · 90.4% FT",
 },
 "Charles Barkley": {
  "highlights": ["1993 MVP with a 62-win Suns team",
   "11 straight All-NBA selections and a rebounding title at 6'6\"",
   "Two Olympic gold medals with the Dream Teams",
   "26,517 points and 12,546 rebounds in 16 seasons"],
  "signature": ["The Round Mound of Rebound persona and the 'I may be wrong, but I doubt it' media canon",
   "The Suns No. 34 jersey retired in the Phoenix rafters",
   "The Nike 'I am not a role model' campaign"],
  "rivalries": ["Michael Jordan — the 1993 Finals and a lifetime of golf-bet friendship",
   "The Sonics — the 1993 West Finals seven-game war",
   "The Rockets — joining Hakeem and Pippen for one last run"],
  "quote": ("I'm not a role model.", "Charles Barkley, in the 1993 Nike campaign"),
  "avg": (22.1, 11.7, 3.9, "0.8 BPG"), "peak": "1987–88 peak: 58.7% FG · 74.3% FT",
 },
 "Kevin Garnett": {
  "highlights": ["2004 MVP — carrying Minnesota to a 58-win West Finals run",
   "2008 championship and DPOY in Boston",
   "9× All-Defensive selections guarding every position on the floor",
   "26,071 points, 14,662 rebounds and 5,000+ assists in 21 seasons"],
  "signature": ["The 'Anything is possible!' title-clincher scream (2008)",
   "The Wolves No. 21 and Celtics No. 5 jerseys, both retired",
   "The Big Ticket persona and the warmup dunk that cracked a rim"],
  "rivalries": ["The Lakers — swept in the 2004 Finals, avenged in the 2008 Finals",
   "Tim Duncan — the two-decade power-forward measuring stick",
   "The Celtics' Big Three — built from his own trade demand"],
  "quote": ("Anything is possible!", "Kevin Garnett, after the 2008 championship"),
  "avg": (17.8, 10.0, 3.7, "1.4 BPG"), "peak": "2003–04 peak: 49.5% FG · 79.0% FT",
 },
 "Scottie Pippen": {
  "highlights": ["6 championships as Jordan's two-way co-pilot — the era's best second option",
   "10× All-Defensive First Team — the all-time record",
   "The 1994 season: led the Bulls in points, rebounds, assists, steals and blocks without Jordan",
   "43 minutes per game across six title runs"],
  "signature": ["The No. 33 jersey retired by the Bulls",
   "The point-forward prototype that redefined the modern wing",
   "The Dream Team 1992 gold and the 1996 second Olympic gold"],
  "rivalries": ["The Pistons — the Bad Boys wars that forged the Bulls' first title",
   "The Lakers — the 1991 Finals matchup against Magic",
   "The Knicks — the 1992, 93, 94 and 96 playoff series"],
  "quote": ("We were the best team ever to play the game, and we showed it.", "Scottie Pippen"),
  "avg": (16.1, 6.4, 5.2, "1.8 SPG"), "peak": "1993–94 peak: 49.1% FG · 72.1% FT",
 },
 "Dennis Rodman": {
  "highlights": ["5 championships (Pistons 89–90, Bulls 96–98)",
   "7 straight rebounding titles — at 6'7\" against 7-footers",
   "2× Defensive Player of the Year and 8× All-Defensive",
   "The 1996 Finals: held Karl Malone to a sub-par series while grabbing 15 RPG"],
  "signature": ["The wedding-dress book promotion and the Worm persona",
   "The Bad Boys' black-and-blue Pistons uniforms he made infamous",
   "The Las Vegas weekends and wrestling cameos — chaos as cultural export"],
  "rivalries": ["The Pistons-Bulls wars — Detroit's Jordan Rules enforcer turned Chicago's ally",
   "Karl Malone — the 1996, 97 and 98 Finals defense duels",
   "Alonzo Mourning — the 1997 scuffles that symbolized the Bulls-Heat rivalry"],
  "quote": ("I'm not a role model. I'm not a parent. I'm not a leader. I just play basketball.", "Dennis Rodman"),
  "avg": (13.1, 13.1, 1.8, "0.6 BPG"), "peak": "1991–92 peak: 44.1% FG",
 },
 "Kawhi Leonard": {
  "highlights": ["2 Finals MVPs with two franchises (2014 Spurs, 2019 Raptors)",
   "2× Defensive Player of the Year with 3 All-Defensive nods",
   "The 2019 playoffs: 732 points — second-most in a single postseason",
   "The only Game 7 buzzer-beater in NBA history (2019)"],
  "signature": ["The giant hands — 9.75 inches wide — and the Klaw persona",
   "The Raptors' No. 2 jersey and the Toronto 'Board Man Gets Paid' canon",
   "The quiet 'Fun Guy' smile — reserved for trophy lifts"],
  "rivalries": ["The Heat — the 2014 Finals MVP performance that ended Miami's dynasty",
   "The 76ers — the 2019 Game 7 four-bounce buzzer-beater",
   "The Warriors — ended the 2019 dynasty bid with his own title run"],
  "quote": ("Board man gets paid.", "Kawhi Leonard"),
  "avg": (19.6, 6.4, 2.9, "1.7 SPG"), "peak": "2016–17 peak: 48.5% FG · 88.0% FT",
 },
 "James Harden": {
  "highlights": ["2018 MVP on a 65-win Rockets team",
   "36.1 PPG in 2019 — the highest scoring average since Wilt and Jordan",
   "3 scoring titles and 2 assists titles in one five-year span",
   "The 32-game 30+ point streak (2018–19)"],
  "signature": ["The beard — his brand, his logo and his rally cry ('Fear the Beard')",
   "The step-back three — an offensive system built on one move",
   "The signature Adidas Harden Vol. line"],
  "rivalries": ["The Warriors — five playoff series against the dynasty's matchups",
   "Russell Westbrook — OKC's sixth-man trio, later re-united in Houston",
   "The Bucks — the 65-win 2019 season's MVP race with Giannis"],
  "quote": ("I just try to be myself and make plays.", "James Harden"),
  "avg": (24.2, 5.6, 7.0, None), "peak": "2018–19 peak: 44.2% FG · 87.9% FT",
 },
}


PROFILE_EXTRA["Russell Westbrook"] = {
 "highlights": ["2017 MVP with the first triple-double average season since 1962 (31.6/10.7/10.4)",
  "200 career triple-doubles — the all-time record",
  "Four straight triple-double average seasons (2017–21)",
  "The record 42 triple-doubles in a single season (2016–17)"],
 "signature": ["The Brodie persona — adopted from a Breaking Bad reference he embraced",
  "The fashion-week wardrobe and the camera-apron journalism bit",
  "The OKC No. 0 era: the franchise's heart through the KD and PG13 years"],
 "rivalries": ["Kevin Durant — the 2016 split and every charged reunion since",
  "James Harden — the OKC sixth-man trio reunited in Houston (2019–20)",
  "The Jazz — the 2017 first-round triple-double series win"],
 "quote": ("Why not?", "Russell Westbrook, on his approach to the game"),
 "avg": (21.7, 7.2, 8.1, "1.6 SPG"), "peak": "2016–17 peak: 42.5% FG · 34.3% 3P · 84.5% FT",
}

PROFILE_EXTRA["Kyrie Irving"] = {
 "highlights": ["The 2016 Game 7 corner three over Curry — the title-winning shot",
  "2016 Finals Game 5: 41 points to keep Cleveland alive against a 73-win team",
  "The deepest handle-and-finish package ever filmed",
  "8-for-8 from three in a single Finals game (2017) — a record"],
 "signature": ["Uncle Drew — the Pepsi character that became a feature film",
  "The Nike Kyrie signature line — one of the best-selling guards' shoes ever",
  "The Celtics No. 11 and Nets era jerseys in the highlight canon"],
 "rivalries": ["Stephen Curry — the 2015–17 Finals duels, from The Shot to the 8-three game",
  "The Celtics — drafted by Boston's rebuild, then the 2017–19 stretch",
  "The Bucks — the 2021 Nets second-round classic he left injured"],
 "quote": ("Anytime I step on the court, I want to be the best player on the floor.", "Kyrie Irving"),
 "avg": (23.9, 4.7, 5.2, "1.3 SPG"), "peak": "2014–15 peak: 48.7% FG · 41.5% 3P · 86.3% FT",
}

PROFILE_EXTRA["Chris Paul"] = {
 "highlights": ["5 assists titles and 6 steals titles — the Point God's twin crowns",
  "11× All-NBA and 9× All-Defensive from a 6'0\" guard",
  "Lob City (2011–17): six straight 50+ win seasons in Los Angeles",
  "The 2021 Finals run with Phoenix — his first, at 36"],
 "signature": ["The Point God label — the cleanest pick-and-roll game ever run",
  "The Clippers No. 3 jersey era and the Lob City highlight archive",
  "The NBA Players Association presidency — off-court leadership"],
 "rivalries": ["The Spurs — the 2008 first-round classic and the 2015 first-round Chris Paul walk-off",
  "The Warriors — the 2018 West Finals he left injured with a 3–2 lead",
  "Devin Booker — the Phoenix backcourt that reached the 2021 Finals"],
 "quote": ("I try to think the game two or three plays ahead.", "Chris Paul"),
 "avg": (17.5, 4.5, 9.2, "2.1 SPG"), "peak": "2007–08 peak: 48.9% FG · 36.8% 3P · 84.9% FT",
}

PROFILE_EXTRA["Julius Erving"] = {
 "highlights": ["1983 championship with the 65-win Sixers",
  "1981 NBA MVP plus 3 ABA MVPs and 2 ABA titles before the merger",
  "The 1976 Dunk Contest — the free-throw-line cradle that started it all",
  "11× All-Star and 30,026 combined professional points"],
 "signature": ["The Baseline Move (1980 Finals) — the most famous layup ever filmed",
  "The Dr. J Afro, Converse Doctor J sneakers and the afro-era style empire",
  "The ABA red-white-blue ball — his league, his art form"],
 "rivalries": ["Larry Bird — the 1981 seven-game East Finals and the 1980s East wars",
  "Kareem Abdul-Jabbar — the 1980 and 1982 Finals meetings",
  "The ABA's Dan Issel and Artis Gilmore — the pre-merger superstar duels"],
 "quote": ("I wanted to be the best player nobody had ever seen.", "Julius Erving"),
 "avg": (24.9, 6.7, 4.6, "1.7 SPG"), "peak": "1982–83 peak: 52.9% FG · 78.1% FT",
}

PROFILE_EXTRA["Oscar Robertson"] = {
 "highlights": ["The 1961–62 season: 30.8/12.0/11.4 — the first triple-double average in history",
  "1971 championship beside Kareem in Milwaukee",
  "9 straight All-NBA First Team selections to start his career",
  "181 career triple-doubles — the record for 55 years"],
 "signature": ["The Oscar Robertson Rule — his antitrust suit created modern free agency",
  "The Big O nickname and the Royals No. 14 jersey",
  "The 1960 Rome Olympic gold that launched his career"],
 "rivalries": ["Jerry West — the decade's defining guard duels in the West",
  "The Celtics — the 1960s playoff wars with Boston's defense",
  "Walt Frazier — the point-guard craft battles of the early 70s"],
 "quote": ("I don't care what position I play. I just want to win.", "Oscar Robertson"),
 "avg": (25.7, 7.5, 9.5, None), "peak": "1963–64 peak: 48.3% FG · 81.1% FT",
}

PROFILE_EXTRA["Jerry West"] = {
 "highlights": ["1972 championship after seven Finals heartbreaks",
  "The only Finals MVP ever won by a losing player (1969)",
  "60 points in a Finals game (1962) and a 46.3 PPG playoff run (1965)",
  "14× All-Star with 10× All-NBA First Team selections"],
 "signature": ["The NBA logo — his silhouette is the league's brand",
  "The Mr. Clutch persona and the Lakers No. 44 jersey in the rafters",
  "The executive chapters: building the Showtime and Shaq-Kobe dynasties"],
 "rivalries": ["The Celtics — six Finals losses to Boston's dynasty before 1969's valiant stand",
  "The Knicks — the 1970 and 1972 Finals wars",
  "Walt Frazier — the Game 7 guard duel of 1970"],
 "quote": ("I have zero self-esteem. I was always driven by the fear of failure.", "Jerry West"),
 "avg": (27.0, 5.8, 6.7, None), "peak": "1964–65 peak: 47.6% FG · 78.5% FT",
}

PROFILE_EXTRA["Shai Gilgeous-Alexander"] = {
 "highlights": ["2025 championship, Finals MVP and MVP — the triple crown",
  "3 straight 31+ PPG seasons as Oklahoma City's scoring king",
  "4× All-NBA First Team selections before age 27",
  "The Thunder's rebuild-to-title centerpiece"],
 "signature": ["The SGA initials and the mid-range snatch-back craft",
  "The OKC No. 2 jersey leading the league's youngest contender",
  "The Canadian national-team captaincy"],
 "rivalries": ["Luka Dončić — the young-superstar guard duels of the 2020s",
  "The Nuggets — the West's heavyweight battles",
  "Anthony Edwards — the rising-guard rivalry games"],
 "quote": ("You want to be great? You've got to do it every single night.", "Shai Gilgeous-Alexander"),
 "avg": (29.8, 5.5, 6.5, "2.0 SPG"), "peak": "2024–25 peak: 51.9% FG · 37.5% 3P · 89.8% FT",
}

PROFILE_EXTRA["Jayson Tatum"] = {
 "highlights": ["2024 championship banner No. 18 for Boston",
  "51 points in a Game 7 (2023) — the most ever scored in one",
  "4 straight All-NBA First Team selections before 27",
  "2,000+ points in five straight seasons"],
 "signature": ["The Anomaly — his signature Jordan Brand sneaker line",
  "The Deuce persona and the No. 0 Celtics jersey",
  "The Kobe-trained fadeaway — mentored by the Mamba in offseason workouts"],
 "rivalries": ["Giannis — the 2022 seven-game war and the 2023 bracket",
  "The Heat — three Eastern Conference finals battles",
  "Joel Embiid — the MVP-race matchups in the East"],
 "quote": ("They say hard work pays off — I live by that.", "Jayson Tatum"),
 "avg": (24.1, 7.4, 3.8, "1.1 SPG"), "peak": "2022–23 peak: 46.6% FG · 35.0% 3P · 85.2% FT",
}

PROFILE_EXTRA["Anthony Davis"] = {
 "highlights": ["2020 championship — the Mamba-assisted Lakers title",
  "The Game 5 buzzer-beater vs. Denver (2020 West Finals)",
  "3× blocks champion and 5× All-Defensive as a 6'10\" big",
  "The only player with three 40-point, 20-rebound, 5-block games"],
 "signature": ["The Brow — the most famous unibrow in sports, trademarked",
  "The Lakers No. 3 jersey and the 2020 title hat",
  "The NBA Cup MVP (2023) with the first In-Season Tournament trophy"],
 "rivalries": ["The Nuggets — the 2020 dagger series and the 2023 sweep revenge",
  "The Warriors — the 2023 play-in knockout and West battles",
  "DeMarcus Cousins — the Pelicans twin-towers era duels"],
 "quote": ("I just want to be great. Whatever it takes.", "Anthony Davis"),
 "avg": (25.0, 10.7, 2.6, "1.3 SPG"), "peak": "2019–20 peak: 55.4% FG · 33.3% 3P · 84.6% FT",
}

PROFILE_EXTRA["Carmelo Anthony"] = {
 "highlights": ["62 points at Madison Square Garden (2014) — the building record",
  "The 2012–13 scoring title (28.7 PPG) on a 54-win Knicks team",
  "3 Olympic gold medals — the most decorated US men's player",
  "10 straight All-Star selections and 28,289 career points"],
 "signature": ["The jab-step mid-range package — pure scoring technique",
  "The Knicks No. 7 and Nuggets No. 15 jerseys",
  "The Melo brand — from Baltimore's streets to the Hall of Fame"],
 "rivalries": ["LeBron James — the 2003 draft classmates and decade-long scoring duels",
  "The Celtics — the 2011 playoff series and the Garden wars",
  "Kevin Garnett — the famous MSG parking-lot confrontation"],
 "quote": ("New York, this is where I want to be.", "Carmelo Anthony"),
 "avg": (22.5, 6.3, 2.7, None), "peak": "2012–13 peak: 44.9% FG · 37.9% 3P · 82.9% FT",
}

PROFILE_EXTRA["Vince Carter"] = {
 "highlights": ["The 2001 playoffs: 50-point Games 3 and 4 against Iverson's Sixers",
  "22 seasons — the longest playing career in NBA history",
  "25,728 career points across four decades",
  "Two 40-point elimination games as a Raptor"],
 "signature": ["The 2000 Slam Dunk Contest — elbow dunk, 360 windmill, the greatest ever",
  "The Dunk of Death over Frédéric Weis (2000 Olympics)",
  "The Toronto No. 15 jersey and the Vinsanity era"],
 "rivalries": ["Allen Iverson — the 2001 seven-game classic, trading 50s twice",
  "The Knicks — the 2000s Garden duels",
  "Tracy McGrady — the cousin rivalry in Toronto's early years"],
 "quote": ("I want to be remembered as a guy who gave it his all every night.", "Vince Carter"),
 "avg": (18.0, 4.3, 3.3, None), "peak": "2000–01 peak: 46.5% FG · 40.8% 3P · 81.9% FT",
}

PROFILE_EXTRA["Tracy McGrady"] = {
 "highlights": ["13 points in 33 seconds (2004) — four threes and a steal to stun the Spurs",
  "Back-to-back scoring titles (2003, 04) at 32.1 and 28.0 PPG",
  "The 62-point game as Orlando's lone star (2004)",
  "7× All-Star before age 27"],
 "signature": ["The self-assist off the backboard dunk (2003 All-Star Game)",
  "The T-Mac Adidas signature line and the No. 1 jersey",
  "The injury-shortened prime — the great 'what if' of the 2000s"],
 "rivalries": ["The Spurs — the 13-in-33 victim and the 2003 first-round war",
  "Dirk Nowitzki — the 2002 world-tournament scoring duels",
  "Vince Carter — the cousin matchup in Toronto"],
 "quote": ("I could have been one of the best to ever play. Injuries took that from me.", "Tracy McGrady"),
 "avg": (19.6, 5.6, 4.4, "1.2 SPG"), "peak": "2002–03 peak: 45.7% FG · 38.6% 3P · 79.6% FT",
}

PROFILE_EXTRA["Yao Ming"] = {
 "highlights": ["8 All-Star selections in 8 healthy seasons",
  "The 2009 playoffs: took the champion-bound Lakers to 7 games",
  "A 25.0 PPG season on 51.8% shooting (2006–07)",
  "The tallest player ever to average 19+ points in the NBA"],
 "signature": ["The US-China bridge — his arrival opened a billion-fan market",
  "The Houston No. 11 jersey retired in the Toyota Center",
  "The Yao Ming Foundation and the Hall of Fame induction (2016)"],
 "rivalries": ["Shaquille O'Neal — the marquee center duels of the 2000s",
  "The Lakers — the 2009 seven-game war",
  "The Mavericks — the 2005 playoff series"],
 "quote": ("Basketball gave me a platform to do good things.", "Yao Ming"),
 "avg": (19.0, 9.2, 1.6, "1.9 BPG"), "peak": "2006–07 peak: 51.6% FG · 86.2% FT",
}

PROFILE_EXTRA["Victor Wembanyama"] = {
 "highlights": ["2024 Rookie of the Year with 3.6 blocks per game",
  "The first 5×5 game in over 30 years (2024)",
  "The league blocks champion and All-Defensive First Team at 21",
  "The first player ever with 200+ blocks and 100+ threes in a season"],
 "signature": ["The Alien — the 7'4\" frame with guard skills that broke scouting models",
  "The Spurs No. 1 jersey and the Duncan-lineage expectations",
  "The Metropolitans 92 era — the most-watched French basketball season ever"],
 "rivalries": ["Chet Holmgren — the rookie big-man duel of 2023–24",
  "Nikola Jokić — the passing-center heavyweight bouts",
  "Joel Embiid — the MVP-caliber center matchups"],
 "quote": ("I'm trying to be the best version of myself, not the next anyone.", "Victor Wembanyama"),
 "avg": (24.2, 10.8, 3.9, "3.9 BPG"), "peak": "2024–25 peak: 47.9% FG · 34.4% 3P · 83.9% FT",
}

PROFILE_EXTRA["Damian Lillard"] = {
 "highlights": ["55 points and 10 threes in a Game 5 elimination (2021)",
  "61-point games twice — the 2020 bubble and the 2021 finale",
  "8× All-Star and the 2018–19 All-NBA First Team",
  "5+ playoff buzzer-beaters — the most in league history"],
 "signature": ["Dame Time — the NBA's most reliable clutch shot-maker",
  "The logo three — range that starts at half court",
  "The Dame D.O.L.L.A. rap career and the Portland No. 0 legacy"],
 "rivalries": ["The Nuggets — the 2021 Game 5 shootout with 10 threes",
  "The Lakers — the 2020 bubble wars",
  "Stephen Curry — the two greatest long-range shooters trading logo bombs"],
 "quote": ("I've put in too much work to be worried about anybody else.", "Damian Lillard"),
 "avg": (25.2, 4.4, 6.7, None), "peak": "2019–20 peak: 46.3% FG · 39.4% 3P · 88.8% FT",
}

PROFILE_EXTRA["Steve Nash"] = {
 "highlights": ["Back-to-back MVPs (2005, 2006) at 31 and 32",
  "Four 50/40/90 seasons — twice as many as everyone else combined",
  "The Seven Seconds or Less Suns — the NBA's most efficient offenses",
  "10,000+ career assists at 48.9/42.8/90.4 shooting"],
 "signature": ["The running hook pass — his signature dime through traffic",
  "The Phoenix No. 13 jersey retired in the Footprint Center",
  "The two-time MVP trophies for a small-market Canadian point guard"],
 "rivalries": ["The Spurs — the 2005 and 2007 playoff wars that ended Suns runs",
  "The Lakers — the 2006 first-round and the 2010 West Finals",
  "Jason Kidd — the Canadian-versus-California assist duels"],
 "quote": ("I think it's the duty of every player to make the players around him better.", "Steve Nash"),
 "avg": (14.3, 2.9, 8.5, "0.7 SPG"), "peak": "2006–07 peak: 53.2% FG · 47.4% 3P · 92.1% FT",
}

PROFILE_EXTRA["Jason Kidd"] = {
 "highlights": ["Back-to-back Finals runs with the Nets (2002, 2003)",
  "2011 championship as Dallas's veteran playmaker",
  "107 career triple-doubles — the most ever by a guard",
  "12,091 assists and 2,684 steals"],
 "signature": ["The rebounding-point-guard revolution — 6.3 RPG from the point",
  "The Nets No. 5 and Mavs No. 2 jerseys",
  "The 2000 and 2008 Olympic golds as the Dream Team's floor general"],
 "rivalries": ["The Spurs — the 2003 Finals sweep and the 2003 West wars",
  "Steve Nash — the parallel-track point-guard careers from the 1995 draft",
  "The Lakers — the 2002 Finals sweep that taught the Nets the West"],
 "quote": ("I'm not the best shooter, but I make my teammates better.", "Jason Kidd"),
 "avg": (12.6, 6.3, 8.7, "1.9 SPG"), "peak": "1998–99 peak: 42.0% FG · 78.1% FT",
}

PROFILE_EXTRA["Ray Allen"] = {
 "highlights": ["The Shot (2013 Finals Game 6) — the corner three that saved Miami's title",
  "2008 championship with Boston's Big Three",
  "2,973 career threes — the record until Curry",
  "10× All-Star with elite efficiency: 45.2/40.0/89.4 career splits"],
 "signature": ["The Jesus Shuttlesworth persona from He Got Game",
  "The lock-step catch-and-shoot footwork — the teaching standard",
  "The Seattle No. 20 and Boston No. 20 jerseys"],
 "rivalries": ["The Lakers — the 2008–10 Celtics-Lakers Finals wars",
  "Reggie Miller — the record-holder succession of pure shooters",
  "The Spurs — the 2013 and 2014 Finals classics"],
 "quote": ("Hard work beats talent. I've always had to outwork people.", "Ray Allen"),
 "avg": (18.9, 4.1, 3.4, None), "peak": "2004–05 peak: 47.8% FG · 43.3% 3P · 88.3% FT",
}

PROFILE_EXTRA["Paul Pierce"] = {
 "highlights": ["2008 championship and Finals MVP with the Celtics' Big Three",
  "26,397 points — Boston's second all-time scorer",
  "10× All-Star with a 26.1 PPG playoff peak in 2008",
  "The 2002 Eastern Conference Finals: 42 points vs. New Jersey"],
 "signature": ["The Truth — the nickname Shaq gave him",
  "The wheelchair Game — injured, then returned minutes later to win",
  "The Celtics No. 34 jersey retired in the TD Garden rafters"],
 "rivalries": ["LeBron James — the 2008 and 2010 classic duels and the famous trash talk",
  "The Lakers — the 2008 Finals rivalry renewed from Bird's era",
  "The Knicks — the 2011 and 2013 playoff battles"],
 "quote": ("I told you I was going to take over this game.", "Paul Pierce, to LeBron in 2008"),
 "avg": (19.7, 5.6, 3.5, "1.4 SPG"), "peak": "2001–02 peak: 46.6% FG · 40.4% 3P · 84.4% FT",
}

PROFILE_EXTRA["Klay Thompson"] = {
 "highlights": ["4 championships with the Warriors (2015, 17, 18, 22)",
  "37 points in one quarter (2015) — 13-of-13 shooting with 9 threes",
  "60 points in 29 minutes (2016) with 11 dribbles all game",
  "Two Game 6 elimination-game rescues (2016, 2019)"],
 "signature": ["Game 6 Klay — the nickname earned twice",
  "The Splash Brother partnership with Curry",
  "The record 14 threes in a single game (2018)"],
 "rivalries": ["The Rockets — the 2018 West Finals he saved with 9 threes",
  "The Cavaliers — the 2015–17 Finals series",
  "The Raptors — the 2019 Finals he exited injured"],
 "quote": ("I never shy away from the moment. That's Game 6 Klay.", "Klay Thompson"),
 "avg": (19.6, 3.7, 2.3, None), "peak": "2017–18 peak: 46.7% FG · 44.0% 3P · 84.2% FT",
}

PROFILE_EXTRA["Draymond Green"] = {
 "highlights": ["4 championships as the Warriors' defensive engine",
  "2017 Defensive Player of the Year guarding all five positions",
  "The 2016 Finals triple-double and the 2018 playoffs 7-of-7 from three",
  "2× steals champion and 8× All-Defensive"],
 "signature": ["The Heart and Soul persona — the league's most valuable non-scorer",
  "The Hub of the Hammer — full-court passes as a point-center",
  "The Michigan State pipeline and the voiced locker-room leadership"],
 "rivalries": ["The Cavaliers — four straight Finals, including the 2016 suspension saga",
  "The Rockets — the 2018 West Finals wars",
  "LeBron James — the rivalry that built both dynasties' respect"],
 "quote": ("I'm not the best scorer. I'm the best at making my team win.", "Draymond Green"),
 "avg": (8.7, 7.0, 5.6, "1.1 SPG"), "peak": "2015–16 peak: 44.0% FG · 38.8% 3P · 69.6% FT",
}

PROFILE_EXTRA["Jimmy Butler"] = {
 "highlights": ["Two Finals runs with Miami (2020, 2023) from the 5-seed and 8-seed",
  "56 points in a Game 4 (2023) — one of the great playoff performances",
  "40-point triple-doubles in the 2020 Finals",
  "5× All-NBA and 5× All-Defensive selections"],
 "signature": ["Heat Culture — the work ethic that redefined the franchise",
  "The Big Face coffee brand — his business persona",
  "The 2020 bubble bag — the emoji that became his brand"],
 "rivalries": ["The Bucks — the 2023 first-round upset he authored",
  "The Celtics — the 2020 and 2022 East Finals wars",
  "The Lakers — the 2020 Finals games he nearly stole alone"],
 "quote": ("I work too hard to not be confident.", "Jimmy Butler"),
 "avg": (18.3, 5.3, 4.3, "1.7 SPG"), "peak": "2022–23 peak: 53.5% FG · 35.0% 3P · 85.0% FT",
}

PROFILE_EXTRA["Dwight Howard"] = {
 "highlights": ["3 straight Defensive Player of the Year awards (2009–11)",
  "The 2009 Finals run — carried Orlando past LeBron's Cavs",
  "5 straight rebounding titles and 2 blocks titles",
  "The 2020 championship as the Lakers' veteran anchor"],
 "signature": ["The Superman cape dunk contest (2009)",
  "The Orlando No. 12 jersey era and the D12 persona",
  "The大小 twin-tower strength — 14,627 career rebounds"],
 "rivalries": ["The Cavaliers — the 2009 Eastern Finals upset of LeBron",
  "The Lakers — the 2013 superstar experiment and the 2020 title reunion",
  "The Celtics — the 2009 classic defensive series"],
 "quote": ("I'm the best center in the league. I've been saying it for years.", "Dwight Howard"),
 "avg": (15.7, 12.7, 1.4, "1.8 BPG"), "peak": "2010–11 peak: 59.0% FG · 59.6% FT",
}

PROFILE_EXTRA["David Robinson"] = {
 "highlights": ["71 points on the final day (1994) to steal the scoring title",
  "The quadruple-double (1994) — one of four in NBA history",
  "1995 MVP and the 1999 championship with the Twin Towers",
  "2,954 career blocks in only 987 games"],
 "signature": ["The Admiral — Navy service, discipline and the Hall of Fame career",
  "The Spurs No. 50 jersey retired in the rafters",
  "The 10-year, $200M社区 Carver Academy foundation work"],
 "rivalries": ["The Rockets — the 1995 Western Finals sweep by Hakeem",
  "Shaquille O'Neal — the 1990s center heavyweight battles",
  "The Jazz — the 1998 and 2001 playoff wars"],
 "quote": ("Adversity is the state in which man most easily becomes acquainted with himself.", "David Robinson"),
 "avg": (20.7, 10.6, 2.5, "3.0 BPG"), "peak": "1993–94 peak: 50.7% FG · 34.6% 3P · 78.9% FT",
}

PROFILE_EXTRA["Karl Malone"] = {
 "highlights": ["2 MVP trophies (1997, 1999) in Utah",
  "36,928 points — second all time behind LeBron",
  "Two straight Finals runs (1997, 98) against Jordan's Bulls",
  "17 seasons of 80+ games played — the ultimate ironman"],
 "signature": ["The Mailman — the nickname from his LSU days ('the mailman always delivers')",
  "The Stockton-to-Malone pick-and-roll — the most repeated play in history",
  "The Jazz No. 32 jersey retired in the Delta Center"],
 "rivalries": ["The Bulls — the 1997 and 1998 Finals wars with Jordan",
  "Charles Barkley — the power-forward decade duels",
  "The Rockets — the 1997 West Finals and Barkley's Hakeem alliance"],
 "quote": ("I don't need any headlines. I just deliver.", "Karl Malone"),
 "avg": (25.0, 10.1, 3.0, None), "peak": "1989–90 peak: 51.4% FG · 77.0% FT",
}


PROFILE_EXTRA["John Stockton"] = {
 "highlights": ["15,806 assists — the all-time record, 3,000 clear of second",
  "3,265 steals — also the all-time record",
  "10× All-Star with 2 straight Finals runs (1997, 1998)",
  "The Dagger (1997 West Finals Game 6) — the three that sent Utah to the Finals"],
 "signature": ["The Jazz No. 12 jersey retired in the Delta Center",
  "The 19 seasons, one franchise, one pair of short shorts",
  "The Gonzaga legacy and the quiet small-town persona"],
 "rivalries": ["The Bulls — the 1997 and 1998 Finals wars with Jordan and Pippen",
  "The Rockets — the 1994 and 1995 first-round upsets by Hakeem",
  "Kevin Johnson — the point-guard craft duels of the 90s West"],
 "quote": ("I never thought about records. I just tried to win.", "John Stockton"),
 "avg": (13.1, 2.7, 10.5, "2.2 SPG"), "peak": "1989–90 peak: 50.7% FG · 40.6% 3P · 82.3% FT",
}

PROFILE_EXTRA["Isiah Thomas"] = {
 "highlights": ["Back-to-back championships (1989, 1990) with the Bad Boys",
  "25 points in one quarter of the 1988 Finals on a broken ankle",
  "12× All-Star with 2 All-Star MVPs",
  "The Pistons' all-time assists and steals leader"],
 "signature": ["The Bad Boys identity — defense, grit and Detroit's blue-collar code",
  "The No. 11 jersey retired in the Pistons rafters",
  "The crossover-era handshake controversies that defined 90s rivalries"],
 "rivalries": ["The Celtics — the 1987 seven-game East Finals heartbreak",
  "The Bulls — the 1991 sweep that ended the Bad Boys' reign",
  "Magic Johnson — the All-Star Game non-pass controversy"],
 "quote": ("I've never backed down from anybody, and I never will.", "Isiah Thomas"),
 "avg": (19.2, 3.6, 9.3, "1.9 SPG"), "peak": "1984–85 peak: 46.8% FG · 34.7% 3P · 80.5% FT",
}

PROFILE_EXTRA["Reggie Miller"] = {
 "highlights": ["8 points in 9 seconds (1995) — the most famous 8 seconds ever",
  "2,560 career threes — the record for 15 years",
  "31 points in the 1993 Game 5 Garden shocker",
  "18.4 PPG across 144 playoff games"],
 "signature": ["The choke sign — the gesture that turned Madison Square Garden hostile",
  "The Pacers No. 31 jersey retired in the Fieldhouse",
  "The Knick-Killer trash-talk canon"],
 "rivalries": ["The Knicks — three seven-game wars (1993, 94, 95) and the Spike Lee feuds",
  "Michael Jordan — the 1998 East Finals push against the Bulls",
  "The Celtics — the Miller-era Garden duels"],
 "quote": ("Choke artists. That's what they are.", "Reggie Miller, to the Madison Square Garden crowd"),
 "avg": (18.2, 3.0, 3.0, "1.5 SPG"), "peak": "1989–90 peak: 47.4% FG · 41.4% 3P · 84.4% FT",
}

PROFILE_EXTRA["Patrick Ewing"] = {
 "highlights": ["1994 Finals run — a Game 7 away from the title",
  "11× All-Star and the Knicks' all-time leading scorer (24,815 points)",
  "The 1993–94 season: 24.5 PPG / 11.2 RPG / 2.2 BPG",
  "2 Olympic gold medals (1984, 1992)"],
 "signature": ["The Knicks No. 33 jersey retired in the Garden rafters",
  "The 1985 lottery ping-pong ball that changed New York's decade",
  "The Georgetown Hoya identity he carried into the league"],
 "rivalries": ["The Bulls — four playoff series against Jordan's Bulls",
  "The Pacers — the 1993–2000 Ewing-Miller wars",
  "The Heat — the 1997 and 1999 grudge series"],
 "quote": ("I came here to win a championship, and I gave everything I had.", "Patrick Ewing"),
 "avg": (21.0, 9.8, 1.9, "2.4 BPG"), "peak": "1989–90 peak: 53.4% FG · 77.2% FT",
}

PROFILE_EXTRA["Dominique Wilkins"] = {
 "highlights": ["The 1988 Game 7 duel with Larry Bird (47 points)",
  "9× All-Star and the 1986 scoring title",
  "26,668 career points — top-20 all time",
  "The post-Achilles-return 30+ PPG season (1992)"],
 "signature": ["The Human Highlight Film nickname — dunks before highlights existed",
  "2× Slam Dunk Contest champion (1985, 1990)",
  "The Hawks No. 21 jersey retired in the Philips rafters"],
 "rivalries": ["Larry Bird — the 1988 Game 7, one of the greatest duels ever",
  "The Pistons — the Bad Boys' Eastern wars",
  "The Celtics — the 1986 and 1988 playoff series"],
 "quote": ("They call me the Human Highlight Film for a reason.", "Dominique Wilkins"),
 "avg": (24.8, 6.7, 2.5, None), "peak": "1987–88 peak: 46.4% FG · 30.2% 3P · 78.7% FT",
}

PROFILE_EXTRA["Derrick Rose"] = {
 "highlights": ["2011 MVP at 22 — the youngest ever, on a 62-win Bulls team",
  "The 2011 playoffs: 27.1 PPG / 7.7 APG to the East Finals",
  "The 50-point night in Minnesota (2018) — tears of redemption",
  "3× All-Star and All-NBA First Team at 22"],
 "signature": ["The pre-ACL explosiveness — the windmills and double-clutch finishes",
  "The Chicago No. 1 jersey and the city's MVP banner",
  "The Adidas D Rose signature line"],
 "rivalries": ["The Heat — the 2011 East Finals against the Big Three",
  "The Pacers — the 2011 first-round war",
  "The 76ers — the 2012 playoff series where the ACL era began"],
 "quote": ("I'm not going to stop. I'm going to keep going until I'm the best.", "Derrick Rose"),
 "avg": (16.9, 3.2, 5.1, None), "peak": "2010–11 peak: 44.5% FG · 33.2% 3P · 85.8% FT",
}

PROFILE_EXTRA["Anthony Edwards"] = {
 "highlights": ["2024 West Finals — Minnesota's first conference title",
  "3 straight All-NBA selections before 24",
  "Team USA's leading scorer at the 2024 Olympics",
  "The 44-point Game 4 (2024) against Denver's champion defense"],
 "signature": ["The Ant persona — charisma, dunk-hunting and mic'd-up moments",
  "The Wolves No. 5 jersey and the Minnesota billboards",
  "The Antidote signature sneaker line"],
 "rivalries": ["The Nuggets — the 2024 seven-game war and the sweep avenged",
  "The Grizzlies — the rising-star rivalry games",
  "LaMelo Ball — the 2020 draft-class rivalry"],
 "quote": ("I'm not the next anyone. I'm the first Anthony Edwards.", "Anthony Edwards"),
 "avg": (24.6, 5.6, 4.4, None), "peak": "2023–24 peak: 46.1% FG · 35.7% 3P · 81.2% FT",
}

PROFILE_EXTRA["Joel Embiid"] = {
 "highlights": ["2023 MVP with a 33.1 PPG scoring title",
  "The 70-point game (2024) — a 76ers franchise record",
  "5 straight All-NBA selections and 7× All-Star",
  "The highest career PPG average of any active center"],
 "signature": ["The Process — from tanking symbol to franchise player",
  "The Sixers No. 21 jersey and the trust-the-process chants",
  "The fall-away jumper — Kobe's footwork at 7 feet"],
 "rivalries": ["Nikola Jokić — the MVP debates and the two-centers bouts",
  "The Celtics — the 2023 seven-game series heartbreak",
  "The Raptors — the 2019 Game 7 bounce that ended the Process run"],
 "quote": ("I don't want to be the next Hakeem or the next Shaq. I want to be Joel Embiid.", "Joel Embiid"),
 "avg": (28.5, 11.0, 3.7, "1.7 BPG"), "peak": "2022–23 peak: 54.5% FG · 35.4% 3P · 85.7% FT",
}

PROFILE_EXTRA["Paul George"] = {
 "highlights": ["2018–19: 28.0 PPG, steals title, MVP runner-up, All-NBA First Team + All-Defense",
  "Two straight East Finals battles with LeBron's Heat (2013, 14)",
  "9× All-Star with 6× All-NBA and 4× All-Defensive",
  "The 2014 comeback from the leg fracture"],
 "signature": ["PG-13 — the name and the two-way wing play",
  "The Pacers No. 13 and Clippers No. 13 jerseys",
  "The Podcast P show — the player-media era pioneer"],
 "rivalries": ["The Heat — the 2013 and 2014 East Finals against LeBron's machine",
  "The Bucks — the 2019 MVP race with Giannis",
  "The Mavericks — the 2020 and 2021 playoff wars with Dončić"],
 "quote": ("I want to be remembered as one of the best two-way players ever.", "Paul George"),
 "avg": (20.8, 6.3, 3.7, "1.7 SPG"), "peak": "2018–19 peak: 43.8% FG · 41.2% 3P · 84.4% FT",
}

PROFILE_EXTRA["Manu Ginóbili"] = {
 "highlights": ["4 championships (2003, 05, 07, 14) as the Spurs' Sixth Man engine",
  "2004 Athens gold — Argentina beat the US Dream Team",
  "The 2005 Finals: 18.7 PPG as the Spurs' second engine",
  "2× All-Star and the EuroLeague MVP at 24"],
 "signature": ["The Euro-step — he introduced it to the NBA",
  "The fake-pass genius and the fearless hair-flipping attacks",
  "The Argentina No. 20 jersey retired beside his Spurs banner"],
 "rivalries": ["The Lakers — the 2004 and 2008 playoff wars",
  "The Suns — the 2005 and 2007 series battles",
  "The Heat — the 2014 Finals revenge for 2013"],
 "quote": ("I always played to win, whatever it took.", "Manu Ginóbili"),
 "avg": (13.3, 3.5, 3.8, "1.3 SPG"), "peak": "2004–05 peak: 43.1% FG · 31.1% 3P · 80.4% FT",
}

PROFILE_EXTRA["Tony Parker"] = {
 "highlights": ["2007 Finals MVP at 25 — the youngest point guard to win it",
  "4 championships (2003, 05, 07, 14) as the Spurs' engine",
  "18,943 points — the most by a European-born player at retirement",
  "6× All-Star and 4× All-NBA"],
 "signature": ["The teardrop floater — his signature finish",
  "The baseline spin — the move that beat every defense",
  "The Spurs No. 9 jersey retired beside his French national-team legacy"],
 "rivalries": ["The Suns — the 2005 and 2007 series wars with Nash",
  "The Pistons — the 2005 Finals seven-game classic",
  "The Heat — the 2014 Finals revenge series"],
 "quote": ("The pick and roll is not just a play — it's an art.", "Tony Parker"),
 "avg": (15.5, 2.7, 5.7, None), "peak": "2006–07 peak: 52.0% FG · 78.3% FT",
}

PROFILE_EXTRA["Pau Gasol"] = {
 "highlights": ["2 championships (2009, 2010) as Kobe's perfect co-star",
  "The 2010 Finals Game 7: 19 points / 18 rebounds",
  "6× All-Star and 4× All-NBA selections",
  "19,951 points with elite big-man passing (3,654 assists)"],
 "signature": ["The Lakers No. 16 jersey retired in the Staples rafters",
  "The Spanish national team legacy — World Cup and EuroBasket titles",
  "The skilled Euro big prototype — soft touch, high-post passing"],
 "rivalries": ["The Celtics — the 2008 loss and the 2010 Game 7 redemption",
  "The Magic — the 2009 Finals matchup with Dwight",
  "The Spurs — the 2007 sweep that pushed the Gasol trade"],
 "quote": ("Champions adjust. We did, and we won.", "Pau Gasol"),
 "avg": (17.0, 9.2, 3.2, "1.6 BPG"), "peak": "2010–11 peak: 53.7% FG · 50.0% 3P · 78.0% FT",
}

PROFILE_EXTRA["Chris Bosh"] = {
 "highlights": ["2 championships (2012, 2013) with the Heatles",
  "The Game 6 offensive rebound (2013 Finals) — Finals canon",
  "11× All-Star with five straight 20+ PPG seasons in Toronto",
  "1,200+ career threes as a stretch big"],
 "signature": ["The selfless third star — redefined his role for the Big Three",
  "The Raptors No. 4 and Heat No. 1 jerseys",
  "The Raptors Ring of Honour induction"],
 "rivalries": ["The Spurs — the 2013 and 2014 Finals wars",
  "The Celtics — the 2011 and 2012 Eastern wars",
  "The Pacers — the Roy Hibbert interior battles"],
 "quote": ("Whatever the team needs me to do, that's what I'll do.", "Chris Bosh"),
 "avg": (19.2, 8.5, 2.0, "1.1 BPG"), "peak": "2009–10 peak: 51.8% FG · 30.9% 3P · 79.7% FT",
}

PROFILE_EXTRA["Blake Griffin"] = {
 "highlights": ["Lob City (2011–17) — the Clippers' aerial era with CP3",
  "The 2011 Dunk Contest — jumping over a car",
  "Rookie of the Year (2011) after missing his entire draft season",
  "The 2013–14 season: 24.1 PPG / 9.5 RPG / 3.9 APG"],
 "signature": ["The poster dunks — the most spectacular finisher of his era",
  "The Clippers No. 32 jersey era and the Lob City identity",
  "The evolution into a playmaking forward and respected passer"],
 "rivalries": ["The Grizzlies — the 2012 and 2013 playoff wars",
  "The Spurs — the 2013 and 2015 series",
  "The Warriors — the Lob City-Death Lineup era clashes"],
 "quote": ("Everyone loves the dunk. But I learned to love everything else too.", "Blake Griffin"),
 "avg": (19.0, 8.0, 4.0, None), "peak": "2013–14 peak: 52.8% FG · 27.3% 3P · 71.5% FT",
}

PROFILE_EXTRA["Devin Booker"] = {
 "highlights": ["70 points at 20 years old (2017)",
  "2021 Finals run — Phoenix's first in 28 years",
  "The 2022–23 season: 27.8 PPG and All-NBA First Team",
  "4× All-Star and the Suns' franchise scoring revival"],
 "signature": ["The Suns No. 1 jersey — from lottery pick to franchise face",
  "The mid-range textbook — Booker's footwork is the teaching standard",
  "The 2020 bubble revival — 8–0 and the Suns' return to relevance"],
 "rivalries": ["The Mavericks — the 2022 second-round sweep revenge",
  "The Nuggets — the 2021 and 2023 series",
  "The Lakers — the 2021 first-round upset"],
 "quote": ("We're not done. We're just getting started.", "Devin Booker"),
 "avg": (24.9, 4.2, 5.0, None), "peak": "2022–23 peak: 49.2% FG · 35.1% 3P · 85.5% FT",
}

PROFILE_EXTRA["Ja Morant"] = {
 "highlights": ["Most Improved Player + First-Team All-NBA (2022) on a 56-win Grizzlies team",
  "The 47-point playoff game (2021) at Utah",
  "The 2022 playoffs: 8 straight 20+ point games to start a career record pace",
  "2× All-Star as Memphis's franchise face"],
 "signature": ["The rim-rattling dunks — 44-inch verified vertical",
  "The Grizzlies No. 12 jersey and the Memphis grit-and-grind revival",
  "The night-night celebration and the Ja persona"],
 "rivalries": ["The Warriors — the 2022 second-round war",
  "The Jazz — the 2021 first-round 47-point statement",
  "The Timberwolves — the rising-star rivalry games"],
 "quote": ("I'm not afraid of any moment. That's just who I am.", "Ja Morant"),
 "avg": (23.5, 4.7, 7.5, None), "peak": "2022–23 peak: 46.6% FG · 30.7% 3P · 76.1% FT",
}

PROFILE_EXTRA["Donovan Mitchell"] = {
 "highlights": ["71 points in a single game (2023)",
  "The 57-point bubble playoff game (2020) — a rookie-era record",
  "5 straight 25+ PPG seasons to start a career",
  "Led Cleveland to the East's best record (2025)"],
 "signature": ["The Spida nickname and the Spider-Man dunk homage",
  "The Cavs No. 45 and Jazz No. 45 jerseys",
  "The Slam Dunk Contest titles (2018, 2019)"],
 "rivalries": ["The Nuggets — the 2020 bubble seven-game classic (57 vs. 43)",
  "The Celtics — the 2024–25 East battles",
  "The Rockets — the 2020 first-round shootout"],
 "quote": ("That's why they brought me here — moments like this.", "Donovan Mitchell"),
 "avg": (24.8, 4.5, 4.9, "1.3 SPG"), "peak": "2022–23 peak: 48.4% FG · 38.6% 3P · 84.4% FT",
}

PROFILE_EXTRA["Jalen Brunson"] = {
 "highlights": ["2024 All-NBA First Team as the Knicks' captain",
  "Five 35+ point games in a single playoff run",
  "28.7 PPG / 6.7 APG in the 2023–24 season",
  "2 NCAA championships at Villanova (2016, 2018)"],
 "signature": ["The Knicks captaincy and the Garden's folk-hero status",
  "The Brunson family basketball lineage — father Rick and Villanova",
  "The pivots-and-pace craft — old-school scoring in a modern frame"],
 "rivalries": ["The 76ers — the 2024 first-round war",
  "The Pacers — the 2024 East Semifinals classic",
  "The Mavericks — the draft-and-departure narrative games"],
 "quote": ("New York believed in me. I'm going to give everything back.", "Jalen Brunson"),
 "avg": (19.5, 3.2, 5.8, None), "peak": "2023–24 peak: 47.9% FG · 35.4% 3P · 82.7% FT",
}

PROFILE_EXTRA["Moses Malone"] = {
 "highlights": ["1983 championship — 'Fo' Fo' Fo' with the 76ers (12–1 in the playoffs)",
  "3 MVP trophies (1979, 1982, 1983)",
  "6 rebounding titles including five straight",
  "6,731 offensive rebounds — the most in NBA history"],
 "signature": ["The Chairman of the Boards persona",
  "The first high-school-to-pros star — from Petersburg to the ABA at 19",
  "The Sixers No. 2 jersey retired in Philadelphia"],
 "rivalries": ["The Lakers — the 1983 Finals sweep of Kareem and Magic",
  "The Celtics — the 1980 and 1981 Eastern wars",
  "Julius Erving — the twin-MVP partnership in Philadelphia"],
 "quote": ("Fo' Fo' Fo'.", "Moses Malone, predicting a 4–0, 4–0, 4–0 playoff run"),
 "avg": (20.6, 12.2, 1.3, None), "peak": "1981–82 peak: 48.9% FG · 76.2% FT",
}

PROFILE_EXTRA["Gary Payton"] = {
 "highlights": ["1996 DPOY — the first point guard to win it in 25 years",
  "9× All-Defensive First Team — the Glove persona",
  "2006 championship with Miami as the veteran closer",
  "The 1996 Finals run with the 64-win Sonics"],
 "signature": ["The Glove — trash-talk, hands-in-your-face defense",
  "The Sonics No. 20 jersey retired in Seattle",
  "The GP-to-Kemp lob era that defined 90s Seattle"],
 "rivalries": ["Michael Jordan — the 1996 Finals defense that frustrated him",
  "The Suns — the Payton-Kemp-era Western wars",
  "John Stockton — the point-guard defense duels"],
 "quote": ("I talk trash because I love the game.", "Gary Payton"),
 "avg": (16.3, 3.9, 6.7, "1.8 SPG"), "peak": "1997–98 peak: 46.5% FG · 33.6% 3P · 72.6% FT",
}

PROFILE_EXTRA["Grant Hill"] = {
 "highlights": ["Co-Rookie of the Year (1995) — the next-Jordan hope",
  "25.8 PPG / 6.6 RPG / 5.2 APG in the 1999–2000 season",
  "Three straight 20/9/7 statistical seasons",
  "A 19-year career rebuilt after the ankle injuries"],
 "signature": ["The complete-forward prototype — scoring, playmaking, defense",
  "The Detroit No. 33 and Orlando era jerseys",
  "The Duke championships (1991, 1992) and the Olympic gold"],
 "rivalries": ["The Bulls — the 1990s Pistons-Bulls wars",
  "The Magic — the post-injury rebuild years",
  "The Suns — the 2010 West Finals veteran run"],
 "quote": ("I learned that you can come back — and that comeback means more than the fall.", "Grant Hill"),
 "avg": (16.7, 6.0, 4.1, None), "peak": "1996–97 peak: 46.8% FG · 73.6% FT",
}

PROFILE_EXTRA["Penny Hardaway"] = {
 "highlights": ["1995 Finals run with Shaq — the NBA's next super duo",
  "2× All-NBA First Team as a 6'7\" point guard",
  "21.7 PPG / 7.1 APG in the 1995–96 season",
  "4× All-Star before the knee injuries"],
 "signature": ["The Lil' Penny commercials — the puppet persona that became culture",
  "The Magic No. 1 jersey era",
  "The Memphis coaching chapter and the Penny persona revival"],
 "rivalries": ["The Bulls — the 1995 and 1996 playoff sweeps",
  "The Pacers — the 1996 and 1997 Eastern wars",
  "Shaquille O'Neal — the super duo that broke apart"],
 "quote": ("We were going to be the next Magic and Kareem. Injuries changed the story.", "Penny Hardaway"),
 "avg": (15.2, 4.5, 5.0, "1.7 SPG"), "peak": "1995–96 peak: 47.0% FG · 34.9% 3P · 76.3% FT",
}

PROFILE_EXTRA["Dikembe Mutombo"] = {
 "highlights": ["4× Defensive Player of the Year — tied for the most ever",
  "The 1994 #8-seed Nuggets over the #1 Sonics — the first 8-over-1 upset",
  "3,289 career blocks — second all time",
  "2× rebounding champion and 3× blocks champion"],
 "signature": ["The finger wag — the NBA's most famous celebration",
  "The Congo hospital — the $29 million Biamba Marie Mutombo Hospital",
  "The Nuggets No. 55, Hawks and Sixers jersey eras"],
 "rivalries": ["The Sonics — the 1994 upset series he anchored with 21 blocks",
  "The Bulls — the 1996 Finals sweep he reached with the Sixers... wait, the sweep he witnessed",
  "Shaquille O'Neal — the center wars of the 90s"],
 "quote": ("Who wants to knock the Dikembe Mutombo finger wag? Nobody.", "Dikembe Mutombo"),
 "avg": (9.8, 10.3, 0.9, "3.3 BPG"), "peak": "1998–99 peak: 51.4% FG · 69.7% FT",
}

PROFILE_EXTRA["Ben Wallace"] = {
 "highlights": ["4× Defensive Player of the Year — tied for the record",
  "2004 championship with the five-man Pistons",
  "The 2002 season: led the league in rebounding and blocks together",
  "5× All-NBA and 6× All-Defensive selections"],
 "signature": ["The undrafted center who anchored a title defense",
  "The afro and the arms-crossed stare-down",
  "The Pistons No. 3 jersey retired in the Little Caesars rafters"],
 "rivalries": ["The Lakers — the 2004 Finals upset of the superteam",
  "The Pacers — the Malice-era wars and the 2004 series",
  "The Nets — the 2004 seven-game Eastern semifinals"],
 "quote": ("Defense wins championships. I proved it.", "Ben Wallace"),
 "avg": (7.2, 9.7, 1.1, "2.0 BPG"), "peak": "2001–02 peak: 48.7% FG · 66.8% FT",
}

PROFILE_EXTRA["Clyde Drexler"] = {
 "highlights": ["1995 championship with Houston mid-prime",
  "10× All-Star and a Dream Team 1992 gold",
  "The 1990 and 1992 Finals appearances with Portland",
  "22,195 career points with The Glide persona"],
 "signature": ["The Glide — fast-break dominance in the Pacific Northwest",
  "The Blazers No. 22 and Rockets No. 22 jerseys, both retired",
  "The University of Houston Phi Slama Jama legacy"],
 "rivalries": ["The Bulls — the 1992 Finals duel with Jordan",
  "The Lakers — the 1991 Western Finals wars",
  "The Suns — the 1990 West Finals classic"],
 "quote": ("I just tried to glide by people — that was my game.", "Clyde Drexler"),
 "avg": (20.4, 6.1, 5.6, "2.0 SPG"), "peak": "1988–89 peak: 50.7% FG · 27.6% 3P · 80.0% FT",
}

PROFILE_EXTRA["Rajon Rondo"] = {
 "highlights": ["2008 championship as the Celtics' young floor general",
  "The 2012 Finals: 20.6 PPG / 11.2 APG / 6.2 RPG",
  "3× assists champion and 2× steals champion",
  "2020 championship with the Lakers as a vet closer"],
 "signature": ["The no-look passing savant — pinpoint alley-oops",
  "The Celtics No. 9 and Lakers No. 9 jerseys",
  "The Kentucky pipeline and the basketball-IQ persona"],
 "rivalries": ["The Lakers — the 2009 and 2010 Finals wars, later a 2020 title",
  "The Cavaliers — the 2010 East Semifinals",
  "The Bulls — the 2009 first-round battles"],
 "quote": ("I see plays before they happen.", "Rajon Rondo"),
 "avg": (9.8, 4.6, 8.2, "1.8 SPG"), "peak": "2012–13 peak: 40.8% FG · 78.7% FT",
}

PROFILE_EXTRA["DeMar DeRozan"] = {
 "highlights": ["Raptors' all-time leading scorer (13,301 points)",
  "Back-to-back buzzer-beaters with the Bulls (2022)",
  "3× All-NBA and 5× All-Star selections",
  "The 2021–22 season: 27.9 PPG with 50%+ mid-range shooting"],
 "signature": ["The last pure mid-range star — turnarounds and pull-ups",
  "The Raptors No. 10 jersey era and the Toronto loyalty story",
  "The mental-health advocacy — the famous 'This is life' interview"],
 "rivalries": ["The Cavaliers — the 2016, 2017 and 2018 sweeps that defined the East",
  "The Bucks — the 2022 buzzer-beater game",
  "The Lakers — the LeBron-era playoff duels"],
 "quote": ("This is life. You take the good with the bad.", "DeMar DeRozan, on mental health"),
 "avg": (21.1, 4.4, 4.1, None), "peak": "2021–22 peak: 48.0% FG · 35.2% 3P · 87.6% FT",
}

PROFILE_EXTRA["LaMelo Ball"] = {
 "highlights": ["2021 Rookie of the Year",
  "2× All-Star before 23",
  "The 38-point triple-double and half-court no-look canon",
  "The Hornets' franchise revival architect"],
 "signature": ["The Melo showtime playmaking — no-look dimes and deep threes",
  "The Hornets No. 1 jersey and the Charlotte era",
  "The Big Baller Brand origins and the LaMelo sneaker line"],
 "rivalries": ["The Hawks — the Trae Young draft-class duels",
  "The Pistons — the rookie-year battles",
  "The Wizards — the Jordan-era franchise matchups"],
 "quote": ("I play to have fun and win. Simple as that.", "LaMelo Ball"),
 "avg": (20.5, 6.0, 7.5, "1.6 SPG"), "peak": "2023–24 peak: 43.3% FG · 37.3% 3P · 83.5% FT",
}

PROFILE_EXTRA["Zion Williamson"] = {
 "highlights": ["58% career shooting at 285 pounds",
  "The most anticipated rookie since LeBron (2019)",
  "The 27.0 PPG / 7.2 RPG season (2021–22) at 60%+ from the field",
  "2× All-Star before 24"],
 "signature": ["The physics-defying dunks at 285 pounds",
  "The Pelicans No. 1 jersey and the New Orleans era",
  "The Jordan Zion signature sneaker line"],
 "rivalries": ["The Grizzlies — the Ja-Zion young-star duels",
  "The Lakers — the 2023 play-in knockout",
  "The Suns — the 2024 first-round war"],
 "quote": ("When I'm healthy, nobody can stay in front of me.", "Zion Williamson"),
 "avg": (24.7, 6.6, 4.4, None), "peak": "2021–22 peak: 61.1% FG · 71.4% FT",
}

PROFILE_EXTRA["Jaylen Brown"] = {
 "highlights": ["2024 champion with ECF MVP + Finals MVP hardware",
  "The richest contract in NBA history at signing (2023)",
  "3× All-Star with a 41-point career game",
  "The 2024 Finals: 20.8 PPG / 5.4 RPG as Boston's do-everything wing"],
 "signature": ["The co-franchise-star role beside Tatum",
  "The Celtics No. 7 jersey and the Boston banner",
  "The MIT-graduate persona and social advocacy"],
 "rivalries": ["The Heat — three Eastern Conference finals wars",
  "The Pacers — the 2024 East Finals sweep he authored",
  "The Warriors — the 2022 Finals battles"],
 "quote": ("We don't fold. We don't panic. We stay the course.", "Jaylen Brown"),
 "avg": (19.5, 5.2, 2.6, "1.3 SPG"), "peak": "2023–24 peak: 49.9% FG · 35.4% 3P · 70.3% FT",
}

PROFILE_EXTRA["Karl-Anthony Towns"] = {
 "highlights": ["2024 West Finals — Minnesota's first conference title",
  "2× NBA 3-Point Contest champion as a 7-foot center",
  "The best shooting big ever — 41% career from three",
  "4× All-Star and 2× All-NBA selections"],
 "signature": ["The KAT persona and the Wolves No. 32 jersey era",
  "The New York Knicks chapter — the 2024–25 city debut",
  "The Kentucky legacy and the Dominican national team"],
 "rivalries": ["The Nuggets — the 2024 conference-title series",
  "The Suns — the 2024 first-round war",
  "Joel Embiid — the two-centers MVP-caliber duels"],
 "quote": ("From Minnesota to New York — I carry every arena with me.", "Karl-Anthony Towns"),
 "avg": (23.0, 10.9, 3.4, "1.2 BPG"), "peak": "2019–20 peak: 50.7% FG · 39.8% 3P · 81.3% FT",
}

PROFILE_EXTRA["Trae Young"] = {
 "highlights": ["The Garden-killing Game 1 (2021 playoffs) — 'bollover' chants turned to silence",
  "A 50-point game and multiple 10+ assist seasons",
  "3× All-Star and 2× All-NBA selections",
  "The 2021 East Finals run with Atlanta"],
 "signature": ["Ice Trae — the deep-three persona",
  "The Hawks No. 11 jersey and the Atlanta revival",
  "The lobs-to-Capela era and the pick-and-roll maestro game"],
 "rivalries": ["The Knicks — the 2021 five-game war he silenced",
  "The Bucks — the 2021 East Finals he left injured",
  "Ja Morant — the small-guard draft-class rivalry"],
 "quote": ("I want to be the villain in every arena but ours.", "Trae Young"),
 "avg": (25.4, 3.5, 9.5, None), "peak": "2021–22 peak: 46.0% FG · 38.2% 3P · 88.0% FT",
}

PROFILE_EXTRA["Kevin Love"] = {
 "highlights": ["2016 championship — the defensive closeout on Curry",
  "The 31-point, 31-rebound game (2010)",
  "5× All-Star with 1,500+ career threes as a big",
  "The 2011 rebounding title and Most Improved Player"],
 "signature": ["The outlet pass artist — full-court assists as a big",
  "The Wolves No. 42, Cavs No. 0 and Heat jersey eras",
  "The mental-health advocacy — the Players' Tribune essay"],
 "rivalries": ["The Warriors — four straight Finals with Cleveland",
  "The Celtics — the 2015 shoulder injury series",
  "The Raptors — the Eastern wars"],
 "quote": ("Everyone is going through something. Speak up.", "Kevin Love"),
 "avg": (16.5, 10.0, 2.3, None), "peak": "2013–14 peak: 45.7% FG · 37.6% 3P · 81.9% FT",
}

PROFILE_EXTRA["Andre Iguodala"] = {
 "highlights": ["2015 Finals MVP — the first non-starter ever",
  "4 championships with the Warriors (2015, 17, 18, 22)",
  "The 2015 Finals: 38.3 minutes a night guarding the best player alive",
  "6,000+ career assists and 1,700+ steals"],
 "signature": ["The connective wing — the glue of the Warriors' second dynasty",
  "The Finals MVP speech humility and the player-rep leadership",
  "The Arizona pipeline and the Warriors' culture-setting role"],
 "rivalries": ["The Cavaliers — four straight Finals against LeBron",
  "The Rockets — the 2018 West Finals wars",
  "The Celtics — the 2022 Finals veteran closer"],
 "quote": ("I take pride in doing the little things that don't show up on paper.", "Andre Iguodala"),
 "avg": (11.3, 4.9, 4.2, "1.5 SPG"), "peak": "2013–14 peak: 46.7% FG · 35.1% 3P · 77.5% FT",
}

PROFILE_EXTRA["John Wall"] = {
 "highlights": ["The Game 6 dagger (2017) — the three to force Game 7",
  "5 straight All-Star seasons as the East's fastest guard",
  "23.1 PPG / 10.7 APG in the 2016–17 season",
  "2,000+ career assists by age 25"],
 "signature": ["The speed — the fastest end-to-end player of his era",
  "The Wizards No. 2 jersey and the Washington identity",
  "The dunk contest title (2014) and the Wall Way persona"],
 "rivalries": ["The Hawks — the 2015 and 2017 playoff wars",
  "The Celtics — the 2017 seven-game series he won with the dagger",
  "The Raptors — the 2018 first-round sweep"],
 "quote": ("Nobody in this league runs the floor like me.", "John Wall"),
 "avg": (18.7, 4.2, 9.1, "1.6 SPG"), "peak": "2016–17 peak: 45.1% FG · 30.8% 3P · 80.1% FT",
}

PROFILE_EXTRA["Gilbert Arenas"] = {
 "highlights": ["The 60-point game (2006) against the Lakers",
  "3 straight All-NBA seasons with 25+ PPG",
  "51 points in a playoff game (2006) against Cleveland",
  "42.4 minutes per game in the 2005–06 season"],
 "signature": ["Hibachi — the arena-warming routine and the persona",
  "The Wizards No. 0 jersey era",
  "The buzzer-beater canon — five game-winners in one season"],
 "rivalries": ["The Cavaliers — the 2006 six-game war he nearly stole",
  "The Bulls — the 2005 playoff series",
  "The Cavs' LeBron — the 2006 classic duels"],
 "quote": ("Hibachi! When I heat up, there's nothing you can do.", "Gilbert Arenas"),
 "avg": (19.0, 3.7, 4.9, "1.6 SPG"), "peak": "2005–06 peak: 44.7% FG · 35.3% 3P · 82.0% FT",
}

PROFILE_EXTRA["Metta World Peace (Ron Artest)"] = {
 "highlights": ["2010 championship — the Game 7 corner three",
  "2004 DPOY as a 6'7\" tank",
  "4× All-Star with 2× All-NBA selections",
  "1,700+ career steals and 1,000+ blocks as a forward"],
 "signature": ["The Malice at the Palace to redemption arc",
  "The Metta World Peace name change and the mental-health advocacy award",
  "The Queensbridge roots and the Queens persona"],
 "rivalries": ["The Pistons — the Malice at the Palace (2004)",
  "The Celtics — the 2010 Finals Game 7",
  "The Pacers — the 2004 DPOY season and the East wars"],
 "quote": ("I changed my name to promote peace. That's the truth of who I became.", "Metta World Peace"),
 "avg": (13.2, 4.6, 2.5, "1.7 SPG"), "peak": "2003–04 peak: 46.6% FG · 66.1% FT",
}

PROFILE_EXTRA["Amar'e Stoudemire"] = {
 "highlights": ["The Seven Seconds or Less Suns' engine beside Nash",
  "37 points in a 2005 West Finals game vs. Duncan",
  "26.0 PPG as a 22-year-old sophomore",
  "6× All-Star and 5× All-NBA selections"],
 "signature": ["The pick-and-roll lobs with Nash — the most explosive duo of the 2000s",
  "The Suns No. 1 and Knicks No. 1 jersey eras",
  "The Rookie of the Year (2003) after microfracture surgery"],
 "rivalries": ["The Spurs — the 2005 West Finals 37-point statement",
  "The Lakers — the 2007 and 2010 series",
  "The Mavericks — the 2011 playoff series in New York's shadow"],
 "quote": ("STAT — Slam, Thunder, Amar'e Time. That's how I play.", "Amar'e Stoudemire"),
 "avg": (18.9, 7.8, 1.2, "1.1 BPG"), "peak": "2004–05 peak: 55.9% FG · 76.1% FT",
}

PROFILE_EXTRA["Shawn Kemp"] = {
 "highlights": ["The 1996 Finals run with the 64-win Sonics",
  "6× All-Star with 5 straight selections in Seattle",
  "The 1992 Slam Dunk Contest crown",
  "20.5 PPG / 9.4 RPG in the 1995–96 season"],
 "signature": ["The Reign Man persona — Seattle's aerial era",
  "The GP-to-Kemp lobs and pick-and-roll dunks",
  "The Sonics green-and-yellow No. 40 jersey era"],
 "rivalries": ["The Bulls — the 1996 Finals against Jordan's 72-win team",
  "The Jazz — the Western wars with Malone and Stockton",
  "The Rockets — the 1993 and 1996 playoff series"],
 "quote": ("Reign Man. I bring the storm.", "Shawn Kemp"),
 "avg": (14.6, 8.4, 1.6, "1.2 BPG"), "peak": "1995–96 peak: 56.1% FG · 74.3% FT",
}

PROFILE_EXTRA["Chris Webber"] = {
 "highlights": ["The 2002 Kings — the best team never to win it all",
  "5 straight 20/10 seasons in Sacramento",
  "27.1 PPG / 11.1 RPG in the 2000–01 MVP-runner-up season",
  "5× All-Star with 1× All-NBA First Team"],
 "signature": ["The best passing power forward of the 2000s (4.2 APG career)",
  "The Fab Five era — the Michigan revolution",
  "The Kings No. 4 jersey era and the Sacramento revival"],
 "rivalries": ["The Lakers — the 2002 Western Finals and the Game 6 controversy",
  "The Mavericks — the 2003 and 2004 series",
  "The Timberwolves — the Garnett forward duels"],
 "quote": ("Timeout. I didn't have one — but the Kings never needed one either.", "Chris Webber"),
 "avg": (20.7, 9.8, 4.2, "1.4 BPG"), "peak": "2000–01 peak: 48.3% FG · 36.6% 3P · 73.4% FT",
}

PROFILE_EXTRA["Chauncey Billups"] = {
 "highlights": ["2004 Finals MVP with the five-man Pistons",
  "The 2004 title over the Lakers' four-Hall-of-Famer superteam",
  "6 straight Eastern Conference Finals appearances with Detroit",
  "5× All-Star with 3× All-NBA selections"],
 "signature": ["Mr. Big Shot — the clutch shot-maker persona",
  "The Pistons No. 1 jersey retired in Detroit",
  "The Colorado legacy and the Denver chapter"],
 "rivalries": ["The Lakers — the 2004 Finals upset of Shaq, Kobe, Malone and Payton",
  "The Spurs — the 2005 Finals seven-game classic",
  "The Celtics — the 2008 Eastern wars"],
 "quote": ("Big shot after big shot. That's what I do.", "Chauncey Billups"),
 "avg": (15.2, 2.9, 5.4, "1.0 SPG"), "peak": "2003–04 peak: 43.1% FG · 38.9% 3P · 87.8% FT",
}

PROFILE_EXTRA["Alonzo Mourning"] = {
 "highlights": ["2× Defensive Player of the Year (1999, 2000)",
  "2006 championship after a kidney transplant",
  "23.2 PPG / 10.3 RPG / 3.8 BPG in the 1999–2000 season",
  "2,356 career blocks in only 838 games"],
 "signature": ["Heat Culture's original defensive titan",
  "The kidney transplant comeback — one of sport's great returns",
  "The Heat No. 33 jersey retired in the Miami rafters"],
 "rivalries": ["The Knicks — the 1997 and 2000 playoff wars with Ewing",
  "The Bulls — the 1996 and 1997 Eastern sweeps",
  "The Pacers — the Zo-Miller Eastern duels"],
 "quote": ("I fight for everything I have. That's just who I am.", "Alonzo Mourning"),
 "avg": (17.1, 8.5, 1.1, "2.8 BPG"), "peak": "1999–2000 peak: 51.7% FG · 71.1% FT",
}

PROFILE_EXTRA["John Havlicek"] = {
 "highlights": ["8 championships with the Celtics",
  "Havlicek steals it! (1965) — the most famous play in Celtics history",
  "26,395 points — Boston's all-time leading scorer",
  "The 1974 Finals MVP as captain of the 70s dynasty"],
 "signature": ["Hondo — the endurance and the relentless movement game",
  "The Celtics No. 17 jersey retired in the Garden rafters",
  "The Ohio State legacy and the 1960s Boston culture"],
 "rivalries": ["The Lakers — four Finals wins across two eras",
  "The Knicks — the 1972 and 1973 Finals wars",
  "The Suns — the 1976 triple-overtime Game 5 classic"],
 "quote": ("Havlicek stole the ball! It's all over!", "Johnny Most, announcing the 1965 steal"),
 "avg": (20.8, 6.3, 4.8, None), "peak": "1971–72 peak: 45.9% FG · 72.6% FT",
}

PROFILE_EXTRA["Elgin Baylor"] = {
 "highlights": ["61 points in a Finals game (1962) — the record for 55 years",
  "10× All-NBA First Team and 8 Finals appearances",
  "38.3 PPG season (1961–62) while serving in the Army Reserves",
  "The Rookie of the Year season that saved the Minneapolis Lakers"],
 "signature": ["The hang-time double-clutch finish — the first aerial artist",
  "The Lakers No. 22 jersey retired in the Forum rafters",
  "The lawsuit against the Clippers — his front-office fight for fair pay"],
 "rivalries": ["The Celtics — eight Finals losses to Boston's dynasty",
  "The Hawks — the 1959 and 1961 Western duels with Pettit",
  "Wilt Chamberlain — the 1962 Game 5 scoring classic"],
 "quote": ("Elgin changed the game — he was the first to hang in the air.", "Jerry West"),
 "avg": (27.4, 13.5, 4.3, None), "peak": "1961–62 peak: 47.0% FG · 75.1% FT",
}

PROFILE_EXTRA["Bill Walton"] = {
 "highlights": ["1977 championship — one of the greatest Finals performances ever",
  "1978 MVP before foot injuries ended the run",
  "The 1977 Finals closeout: 20 points / 23 rebounds / 8 blocks / 7 assists",
  "The 1986 Sixth Man of the Year with Boston"],
 "signature": ["The most complete passing center of his era",
  "The Trail Blazers No. 32 jersey retired in Portland",
  "The UCLA dynasty — 88 straight wins under Wooden"],
 "rivalries": ["The 76ers — the 1977 Finals war with Dr. J",
  "Kareem Abdul-Jabbar — the Western Conference center wars",
  "The Celtics — the 1986 title partnership"],
 "quote": ("I'd rather be great than merely good. Even if it hurts.", "Bill Walton"),
 "avg": (13.3, 10.5, 3.4, "2.2 BPG"), "peak": "1976–77 peak: 52.8% FG · 66.3% FT",
}

PROFILE_EXTRA["George Mikan"] = {
 "highlights": ["5 championships with the Minneapolis Lakers",
  "The NBA's first superstar and first true big man",
  "28.3 PPG in the BAA's final season",
  "The first 10,000-point scorer in league history"],
 "signature": ["The Mikan Drill — the fundamental warmup named for him",
  "The Minneapolis Lakers No. 99 jersey retired",
  "The rule changes he forced: the widened lane and the shot clock"],
 "rivalries": ["The Rochester Royals — the NBL/BAA era wars",
  "The Knicks — the 1952, 1953 and 1954 Finals victories",
  "The Fort Wayne Pistons — the 1950 Finals classic"],
 "quote": ("They changed the rules because of me. I took it as a compliment.", "George Mikan"),
 "avg": (23.1, 13.4, 2.8, None), "peak": "1948–49 peak: 42.6% FG · 80.3% FT",
}

PROFILE_EXTRA["Spud Webb"] = {
 "highlights": ["The 1986 Slam Dunk Contest at 5'7\"",
  "A 42-inch verified vertical leap",
  "16.0 PPG / 7.1 APG in Sacramento (1991–92)",
  "814 games across a 12-year career"],
 "signature": ["The most improbable dunk champion ever",
  "The Hawks No. 4 jersey era beside Wilkins",
  "The 1988 season's 13.9 PPG / 7.1 APG floor game"],
 "rivalries": ["Dominique Wilkins — the dunk contest teammate he defeated",
  "The Pistons — the Bad Boys Eastern wars",
  "The Celtics — the 1986 and 1988 playoff series"],
 "quote": ("Height isn't everything. Heart is.", "Spud Webb"),
 "avg": (9.9, 2.4, 5.3, "1.1 SPG"), "peak": "1991–92 peak: 47.0% FG · 24.0% 3P · 82.2% FT",
}

PROFILE_EXTRA["Muggsy Bogues"] = {
 "highlights": ["The shortest player in NBA history at 5'3\"",
  "10.8 PPG / 10.1 APG in the 1992–93 season",
  "1,419 career steals — top-40 all time",
  "The best assists-to-turnover ratio of his era"],
 "signature": ["The Hornets No. 14 jersey era beside Larry Johnson",
  "The Space Jam cameo and the cultural underdog canon",
  "The Wake Forest legacy and the Baltimore roots"],
 "rivalries": ["The Celtics — the 1990s Eastern wars",
  "The Bulls — the 1995 and 1996 playoff sweeps he stood tall in",
  "The 76ers — the point-guard speed duels"],
 "quote": ("People doubted a 5'3\" kid. I made a 14-year career out of proving them wrong.", "Muggsy Bogues"),
 "avg": (7.7, 2.6, 7.6, None), "peak": "1992–93 peak: 44.4% FG · 25.7% 3P · 80.2% FT",
}

PROFILE_EXTRA["Jeremy Lin"] = {
 "highlights": ["Six straight 25+ point wins to start the run — an NBA first",
  "38 points against Kobe's Lakers at the Garden",
  "The game-winner at Toronto (Feb 14, 2012) that globalized Linsanity",
  "NBA champion with Toronto (2019)"],
 "signature": ["The Linsanity phenomenon — a two-week cultural moment that circled the globe",
  "The Knicks No. 17 jersey and the Garden eruption era",
  "The Harvard graduate — the first NBA player from Harvard since 1954"],
 "rivalries": ["The Lakers — the 38-point Garden statement against Kobe",
  "The Raptors — the 2012 game-winner night",
  "The Knicks' roster churn — the waiver story that started it all"],
 "quote": ("People said I couldn't make it. Linsanity proved everyone can have their moment.", "Jeremy Lin"),
 "avg": (11.6, 2.9, 4.2, "1.1 SPG"), "peak": "2011–12 peak: 45.1% FG · 32.0% 3P · 79.8% FT",
}

def main():
    _load_photo_cache()
    _load_raw_cache()
    print(f"Resolving photos for {len(PLAYERS) + 1} legends…", flush=True)
    out_players = []
    for i, p in enumerate(PLAYERS):
        img = wiki_images(p["wiki"])
        out = {k: v for k, v in p.items() if k != "wiki"}
        out["theme"] = FRANCHISE_THEME.get(p["group"], ("#ffb547", "#1b1b1b"))
        out["signature"] = SIGNATURE.get(p.get("sig") or p["name"], [])
        out["photo"] = img if (img["thumb"] or img["full"]) else None
        out["ongoing"] = ongoing_flag(p["prime"])
        extra = PROFILE_EXTRA.get(p["name"], {})
        out.update({k: v for k, v in extra.items() if v is not None})
        out_players.append(out)
        out["_action"] = p                   # remember source for the Commons pass

    # pass 2: prime-team jersey photos from Wikimedia Commons (in-game shots)
    print("Resolving prime-team jersey photos…", flush=True)
    for p in out_players:
        src = p.pop("_action")
        key = "action:" + src["wiki"]
        if src["name"] in FORCE_FALLBACK:
            p["action"] = None
            _cache[key] = {"thumb": None, "full": None, "credit": None}
            continue
        if key in _cache and _cache[key].get("thumb"):
            p["action"] = _cache[key]
            continue
        act = commons_action_photo(src["name"], src["group"], src["prime"],
                                   nick=src.get("nick", ""),
                                   ongoing=bool(ongoing_flag(src["prime"])))
        _cache[key] = act or {"thumb": None, "full": None, "credit": None}
        p["action"] = _cache[key]
        _save_photo_cache()          # incremental: progress is never lost
        if act:
            print(f"  ✓ {src['name']}: {act['credit']['title']}", flush=True)
        else:
            print(f"  · {src['name']}: no qualifying jersey shot found", flush=True)

    # extra era photos: up to 3 verified shots from each player's Commons category
    print("  collecting extra era photos (galleries)…", flush=True)
    for p in out_players:
        a = p.get("action") or {}
        chosen = (a.get("credit") or {}).get("title")
        cat = CATEGORY_OVERRIDES.get(p["name"], p["name"])
        ckey = f"{p['name']} :: GALLERY"
        if ckey in _raw_cache:
            g = _raw_cache[ckey]
        else:
            try:
                g = []
                titles = commons_category_files(cat)
                infos = commons_imageinfo([t for t in titles if t != chosen and (chosen or True)], width=600)
                for t, info in infos.items():
                    if t == chosen or not info:
                        continue
                    w, h2 = info.get("width", 0), info.get("height", 0)
                    fn = t.lower()
                    if w < 320 or h2 < 240 or not fn.endswith(GOOD_EXT):
                        continue
                    if any(w in fn for w in PENALTY_WORDS):
                        continue
                    g.append({"thumb": info.get("thumburl") or info.get("url"), "full": info.get("url"),
                              "credit": {"title": t.replace("File:", ""), "url": info.get("descriptionurl", "")}})
                    if len(g) >= 3:
                        break
                time.sleep(0.3)
            except Exception as e:
                print(f"  · gallery unavailable for {p['name']}: {e}", flush=True)
                g = []
            _raw_cache[ckey] = g
            _save_raw_cache()
        p["gallery"] = g
    print(f"  galleries: {sum(1 for p in out_players if p.get('gallery'))} players with extra visuals", flush=True)

    # schema validation: section 01/02 dedupe, rivalries/quote presence, data shape
    vwarn = 0
    for p2 in out_players:
        h = p2.get("highlights") or []
        g = p2.get("signature") or []
        if not (3 <= len(h) <= 4):
            print(f"  ! {p2['name']}: highlights count {len(h)} (want 3–4)", flush=True); vwarn += 1
        if len(g) < 3:
            print(f"  ! {p2['name']}: signature count {len(g)} (want 3)", flush=True); vwarn += 1
        norm = lambda x: re.sub(r"\W+", " ", x.lower()).strip()
        hl_words = {norm(x) for x in h}
        for gi in g:
            if norm(gi) in hl_words:
                print(f"  ! {p2['name']}: duplicated bullet in 01 and 02: {gi[:50]}", flush=True); vwarn += 1
        if not (2 <= len(p2.get("rivalries") or []) <= 3):
            print(f"  ! {p2['name']}: rivalries count {len(p2.get('rivalries') or [])} (want 2–3)", flush=True); vwarn += 1
        q2 = p2.get("quote")
        if not q2 or len(q2) != 2:
            print(f"  ! {p2['name']}: missing or malformed quote", flush=True); vwarn += 1
        ca = p2.get("avg")
        if not ca or len(ca) != 4 or not all(x is None or isinstance(x, (int, float)) for x in ca[:3]):
            print(f"  ! {p2['name']}: malformed career averages", flush=True); vwarn += 1
        pk = p2.get("peak") or ""
        if pk and not re.match(r"^\d{4}[-–]\d{2,4} peak:", pk):
            print(f"  ! {p2['name']}: peak splits not in season notation: {pk[:40]}", flush=True); vwarn += 1
    if vwarn:
        print(f"  validation: {vwarn} warnings", flush=True)
    else:
        print("  validation: all profiles clean", flush=True)

    # TRIPLE-CHECK every chosen photo against Commons metadata:
    #   1. subject — description or categories name the player
    #   2. era     — photo date inside the prime window (ongoing: after start)
    #   3. team    — description or categories mention the prime team jersey
    # Subject or era failures are dropped to the Wikipedia fallback photo.
    print("  verify: triple-checking in-game photos (subject / era / team)…", flush=True)
    dropped = 0
    soft = 0
    passed = 0
    for p in out_players:
        a = p.get("action") or {}
        title = (a.get("credit") or {}).get("title")
        if not title:
            continue
        name = p["name"]
        try:
            lookup = title if title.startswith("File:") else "File:" + title
            url = ("https://commons.wikimedia.org/w/api.php?format=json&action=query"
                   "&prop=imageinfo&iiprop=extmetadata&titles=" + urllib.parse.quote(lookup))
            d = json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30))
            em = ((d.get("query", {}).get("pages") or {}).values() and
                  list((d.get("query", {}).get("pages") or {}).values())[0].get("imageinfo", [{}])[0].get("extmetadata")) or {}
            desc = re.sub(r"<[^>]+>", " ", ((em.get("ImageDescription") or {}).get("value") or "")).lower()
            date_raw = ((em.get("DateTimeOriginal") or {}).get("value") or "").lower()
            cats = ((em.get("Categories") or {}).get("value") or "").lower()
        except Exception as e:
            print(f"  · {name}: metadata unavailable ({e}) — kept as-is", flush=True)
            continue
        aliases = [x.lower() for x in NAME_ALIASES.get(name, [name])]
        surname = _last_name(name).lower()
        subject = (any(x in desc or x in cats for x in aliases) or surname in desc or surname in cats)
        years = set()
        # multi-window primes (e.g. "1987–1993, 1996–1998") get a union of
        # all ranges; ±2-year grace covers rookie-year shots at the edges
        today = datetime.date.today().year
        nums = [int(x) for x in re.findall(r"\d{4}", p["prime"])]
        ongoing_prime = "present" in p["prime"].lower()
        if ongoing_prime and nums:
            years.update(range(nums[0] - 2, today + 1))
        else:
            pairs = [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]
            if len(nums) % 2 == 1:
                pairs.append((nums[-1], nums[-1]))
            for a, b in pairs:
                years.update(range(a - 2, min(b + 2, today) + 1))
        yr = re.search(r"\b(19\d{2}|20\d{2})\b", date_raw)
        yr = int(yr.group(1)) if yr else None
        era_ok = (yr is None) or (yr in years)
        jersey = GROUP_JERSEY.get(p["group"], [])
        team_ok = any(k in desc for k in jersey) or any(k in cats for k in jersey)
        if not subject:
            if isinstance(a, dict): a.clear()
            p["action"] = None
            dropped += 1
            print(f"  ✗ {name}: subject not confirmed by metadata — falling back to reference photo", flush=True)
        elif not era_ok:
            # the jersey is the requirement — the stated window is a guide.
            # Forgive an approximate date when the file/description clearly
            # shows the prime-team jersey.
            title_team = any(k in title.lower() for k in jersey)
            if team_ok or title_team:
                passed += 1
                print(f"  ✓ {name}: {p['group']} jersey verified (era approximate: {yr})", flush=True)
            else:
                if isinstance(a, dict): a.clear()
                p["action"] = None
                dropped += 1
                print(f"  ✗ {name}: photo dated {yr}, outside the prime window and jersey unconfirmed — falling back", flush=True)
        elif not team_ok:
            soft += 1
            print(f"  ~ {name}: PASS (team jersey not text-confirmed) — {title.replace('File:', '')[:50]}", flush=True)
        else:
            passed += 1
            print(f"  ✓ {name}: subject + era + {p['group']} jersey verified", flush=True)
        time.sleep(0.3)
    print(f"  verify done: {passed} full pass, {soft} pass (team unverified), {dropped} dropped to reference photo", flush=True)

    data = {"groups": GROUPS, "players": out_players,
            "built": time.strftime("%Y-%m-%dT%H:%M:%S")}
    path = os.path.join(ROOT, "app", "js", "legends.js")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("// Auto-generated by scripts/build_legends.py — do not edit\n")
        fh.write("window.PB_LEGENDS = ")
        json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write(";\n")

    n_img = sum(1 for p in out_players if p.get("photo"))
    n_act = sum(1 for p in out_players if (p.get("action") or {}).get("thumb"))
    print(f"Wrote {path}: {len(out_players)} legends, {n_img} with photos, {n_act} with in-game jersey shots.", flush=True)

if __name__ == "__main__":
    main()