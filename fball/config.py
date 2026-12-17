"""Settings for the football model. Change things here, not in the other files."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

# Optional free key from football-data.org (register at football-data.org/client/register).
# Without it that source is simply skipped.
FOOTBALL_DATA_KEY = os.environ.get("FOOTBALL_DATA_KEY", "")

UK_BASE = "https://www.football-data.co.uk"
ESPN_BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer"
FDORG_BASE = "https://api.football-data.org/v4"
OLDB_BASE = "https://api.openligadb.de"

USER_AGENT = "Mozilla/5.0 (personal football model)"
REQUEST_PAUSE = float(os.environ.get("REQUEST_PAUSE", "0.4"))

# ----------------------------------------------------------------- competitions
# code: name, region, flag (flagcdn code), and the id each source uses.
#   uk   = football-data.co.uk main-league file code (results, half-time, cards, corners, odds)
#   ukx  = football-data.co.uk extra-league file (results + odds, full-time only)
#   espn = ESPN league slug (fresh results, half-time, goal order, cards)
#   fd   = football-data.org code (needs the free key)
#   oldb = OpenLigaDB league shortcut (Germany)
#   cup  = cup or international competition (no league table; uses ratings from leagues)
C = lambda name, region, flag, **k: {"name": name, "region": region, "flag": flag, **k}
COMPS = {
    # England
    "E0": C("Premier League", "England", "gb-eng", uk="E0", espn="eng.1", fd="PL"),
    "E1": C("Championship", "England", "gb-eng", uk="E1", espn="eng.2", fd="ELC"),
    "E2": C("League One", "England", "gb-eng", uk="E2", espn="eng.3"),
    "E3": C("League Two", "England", "gb-eng", uk="E3", espn="eng.4"),
    "EC": C("National League", "England", "gb-eng", uk="EC", espn="eng.5"),
    "EFA": C("FA Cup", "England", "gb-eng", espn="eng.fa", cup=True),
    "ELC": C("EFL Cup", "England", "gb-eng", espn="eng.league_cup", cup=True),
    # Scotland
    "SC0": C("Premiership", "Scotland", "gb-sct", uk="SC0", espn="sco.1"),
    "SC1": C("Championship", "Scotland", "gb-sct", uk="SC1", espn="sco.2"),
    "SC2": C("League One", "Scotland", "gb-sct", uk="SC2", espn="sco.3"),
    "SC3": C("League Two", "Scotland", "gb-sct", uk="SC3", espn="sco.4"),
    # Germany
    "D1": C("Bundesliga", "Germany", "de", uk="D1", espn="ger.1", fd="BL1", oldb="bl1"),
    "D2": C("2. Bundesliga", "Germany", "de", uk="D2", espn="ger.2", oldb="bl2"),
    "D3": C("3. Liga", "Germany", "de", espn="ger.3", oldb="bl3"),
    "DFB": C("DFB-Pokal", "Germany", "de", espn="ger.dfb_pokal", oldb="dfb", cup=True),
    # Italy
    "I1": C("Serie A", "Italy", "it", uk="I1", espn="ita.1", fd="SA"),
    "I2": C("Serie B", "Italy", "it", uk="I2", espn="ita.2"),
    "ICU": C("Coppa Italia", "Italy", "it", espn="ita.coppa_italia", cup=True),
    # Spain
    "SP1": C("LaLiga", "Spain", "es", uk="SP1", espn="esp.1", fd="PD"),
    "SP2": C("LaLiga 2", "Spain", "es", uk="SP2", espn="esp.2"),
    "SCR": C("Copa del Rey", "Spain", "es", espn="esp.copa_del_rey", cup=True),
    # France
    "F1": C("Ligue 1", "France", "fr", uk="F1", espn="fra.1", fd="FL1"),
    "F2": C("Ligue 2", "France", "fr", uk="F2", espn="fra.2"),
    "FCF": C("Coupe de France", "France", "fr", espn="fra.coupe_de_france", cup=True),
    # Other European main leagues
    "N1": C("Eredivisie", "Netherlands", "nl", uk="N1", espn="ned.1", fd="DED"),
    "N2": C("Eerste Divisie", "Netherlands", "nl", espn="ned.2"),
    "B1": C("Pro League", "Belgium", "be", uk="B1", espn="bel.1"),
    "P1": C("Liga Portugal", "Portugal", "pt", uk="P1", espn="por.1", fd="PPL"),
    "T1": C("Super Lig", "Turkey", "tr", uk="T1", espn="tur.1"),
    "G1": C("Super League", "Greece", "gr", uk="G1", espn="gre.1"),
    # Extra leagues (football-data.co.uk "new" files)
    "AUT": C("Bundesliga", "Austria", "at", ukx="AUT", espn="aut.1"),
    "SWZ": C("Super League", "Switzerland", "ch", ukx="SWZ", espn="sui.1"),
    "DNK": C("Superliga", "Denmark", "dk", ukx="DNK", espn="den.1"),
    "NOR": C("Eliteserien", "Norway", "no", ukx="NOR", espn="nor.1"),
    "SWE": C("Allsvenskan", "Sweden", "se", ukx="SWE", espn="swe.1"),
    "FIN": C("Veikkausliiga", "Finland", "fi", ukx="FIN", espn="fin.1"),
    "IRL": C("Premier Division", "Ireland", "ie", ukx="IRL", espn="irl.1"),
    "POL": C("Ekstraklasa", "Poland", "pl", ukx="POL", espn="pol.1"),
    "ROU": C("Liga I", "Romania", "ro", ukx="ROU", espn="rou.1"),
    "RUS": C("Premier League", "Russia", "ru", ukx="RUS", espn="rus.1"),
    "ARG": C("Liga Profesional", "Argentina", "ar", ukx="ARG", espn="arg.1"),
    "BRA": C("Serie A", "Brazil", "br", ukx="BRA", espn="bra.1", fd="BSA"),
    "MEX": C("Liga MX", "Mexico", "mx", ukx="MEX", espn="mex.1"),
    "USA": C("MLS", "USA", "us", ukx="USA", espn="usa.1"),
    "JPN": C("J1 League", "Japan", "jp", ukx="JPN", espn="jpn.1"),
    "CHN": C("Super League", "China", "cn", ukx="CHN", espn="chn.1"),
    # ESPN-only leagues
    "KSA": C("Pro League", "Saudi Arabia", "sa", espn="ksa.1"),
    "AUS": C("A-League", "Australia", "au", espn="aus.1"),
    "BRA2": C("Serie B", "Brazil", "br", espn="bra.2"),
    "ARG2": C("Primera Nacional", "Argentina", "ar", espn="arg.2"),
    "COL": C("Primera A", "Colombia", "co", espn="col.1"),
    "CHI": C("Primera Division", "Chile", "cl", espn="chi.1"),
    "URU": C("Primera Division", "Uruguay", "uy", espn="uru.1"),
    "KOR": C("K League 1", "South Korea", "kr", espn="kor.1"),
    "EGY": C("Premier League", "Egypt", "eg", espn="egy.1"),
    "RSA": C("Premiership", "South Africa", "za", espn="rsa.1"),
    "NGA": C("NPFL", "Nigeria", "ng", espn="nga.1"),
    "CYP": C("First Division", "Cyprus", "cy", espn="cyp.1"),
    "ISR": C("Premier League", "Israel", "il", espn="isr.1"),
    # International club competitions
    "UCL": C("Champions League", "Europe", "eu", espn="uefa.champions", fd="CL", cup=True),
    "UEL": C("Europa League", "Europe", "eu", espn="uefa.europa", cup=True),
    "UECL": C("Conference League", "Europe", "eu", espn="uefa.europa.conf", cup=True),
    "LIB": C("Copa Libertadores", "South America", "", espn="conmebol.libertadores", cup=True),
    "SUD": C("Copa Sudamericana", "South America", "", espn="conmebol.sudamericana", cup=True),
    # Women
    "EW1": C("Women's Super League", "England", "gb-eng", espn="eng.w.1", women=True),
    "NWSL": C("NWSL", "USA", "us", espn="usa.nwsl", women=True),
    "UWCL": C("Women's Champions League", "Europe", "eu", espn="uefa.wchampions", cup=True, women=True),
}

# ----------------------------------------------------------------- data
UK_PAST_SEASONS = 3        # past seasons of football-data.co.uk files (for H2H and training)
ESPN_PAST_DAYS = 400       # first run: how far back to read ESPN (later runs only fetch recent days)
ESPN_CHUNK_DAYS = 30       # days per ESPN request (falls back to 7, then 1 if ESPN refuses)
ESPN_SINGLE_DAY_BACKFILL = 60  # if only single days work, how far back to go on the first run
DAYS_AHEAD = 7
PAST_DAYS = 7

# ----------------------------------------------------------------- model
HALF_LIFE_DAYS = 120       # older games count less (half weight after this many days)
TRAIN_DAYS = 730           # ignore games older than this for ratings
TEAM_PRIOR = 6.0           # shrinks team ratings toward average until enough games
LEAGUE_PRIOR = 2.0         # shrinks league strength (cups / Europe) toward average
MIN_TEAM_GAMES = 5
H2H_SHRINK = 12.0          # H2H matters little in football: weight = n / (n + 12)
H2H_MAX = 8
MAX_GOALS = 10

# ----------------------------------------------------------------- betting
BLEND_WEIGHT = 0.5         # trust in the model vs the bookmaker's fair price (1 = model only)
BLEND_MIN_RECORDS = 150
MIN_EV = 0.03
BETS_PER_GAME = 2
PROVEN_MIN_BETS = 100
MAIN_BOOK = "B365"         # Bet365 prices from football-data.co.uk
