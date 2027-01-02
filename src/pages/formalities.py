"""„Formalności przy zakupie mieszkania” (/formalnosci-zakupu/) – lista kroków do odhaczania.

Treść prawna: PUBLISHED=None → tylko podgląd (dla odwiedzających 404, bez linków i mapy strony). Opublikowana decyzją
właściciela 2.01.2027, prawnik sprawdza treść pod publicznym adresem. Podstawy prawne i data sprawdzenia: LAWS i LAW_DATE, opis w docs/strony.md.
Punkt: (klucz, co zrobić, dlaczego, rynek "w"/"p"/"", "k" = tylko z kredytem). Kluczy nie zmieniamy – są w zapisach użytkowników.
"""
from datetime import date

PATH = "/formalnosci-zakupu/"
PUBLISHED: date | None = date(2027, 1, 2)
LAW_DATE = date(2027, 1, 2)

STAGES = (
    {"id": "sprawdz", "name": "Sprawdź mieszkanie i sprzedającego", "when": "zanim cokolwiek wpłacisz",
     "stop": {"w": "Nie wpłacaj pieniędzy, dopóki nie znasz numeru księgi wieczystej i nie wiesz, kto jest właścicielem.",
              "p": "Nie podpisuj rezerwacji, dopóki nie dostaniesz prospektu informacyjnego."},
     "items": (
         ("kw-numer", "Poproś o numer księgi wieczystej i przeczytaj ją samodzielnie",
          "Treść księgi sprawdzisz po numerze w przeglądarce Ministerstwa Sprawiedliwości (ekw.ms.gov.pl).", "w", ""),
         ("kw-2", "Dział II: porównaj właściciela z osobą, która sprzedaje",
          "Jeśli właścicieli jest kilku, sprzedać całe mieszkanie muszą wszyscy. Zapytaj też o małżonka.", "w", ""),
         ("kw-3", "Dział III: poszukaj roszczeń, służebności i egzekucji",
          "Może tu być prawo innej osoby do mieszkania w lokalu albo umowa przedwstępna z kimś innym.", "w", ""),
         ("kw-4", "Dział IV: sprawdź hipotekę",
          "Hipoteka sprzedającego to częsta sytuacja, a nie powód do rezygnacji. Potrzebne będzie zaświadczenie z jego "
          "banku: ile zostało do spłaty i że bank zgodzi się wykreślić hipotekę po spłacie.", "w", ""),
         ("kw-wzmianka", "Sprawdź, czy w księdze nie ma wzmianki",
          "Wzmianka znaczy, że sąd ma nierozpatrzony wniosek. Do tego czasu nie chroni Cię zasada, że można polegać na "
          "treści księgi. Wyjaśnij ją z notariuszem przed podpisaniem umowy.", "w", ""),
         ("nabycie", "Zapytaj, jak sprzedający nabył mieszkanie",
          "Poproś o akt notarialny, a przy spadku o postanowienie sądu albo akt poświadczenia dziedziczenia.", "w", ""),
         ("spoldzielcze", "Przy prawie spółdzielczym poproś o zaświadczenie ze spółdzielni",
          "Takie mieszkanie może nie mieć księgi wieczystej. Zaświadczenie mówi, komu przysługuje prawo do lokalu.", "w", ""),
         ("zaleglosci", "Poproś o zaświadczenie o braku zaległości w opłatach",
          "Wydaje je wspólnota albo spółdzielnia. Zapytaj przy okazji o fundusz remontowy i planowane remonty.", "w", ""),
         ("lokatorzy", "Ustal, czy ktoś tam mieszka lub jest zameldowany",
          "Zaświadczenie o zameldowanych osobach sprzedający dostanie w urzędzie miasta. Zapytaj też o najemców.", "w", ""),
         ("stan", "Obejrzyj mieszkanie drugi raz, najlepiej z fachowcem",
          "Sprawdź instalacje, wilgoć i okna. Zapytaj sąsiadów o hałas i budynek.", "w", ""),
         ("prospekt", "Weź od dewelopera prospekt informacyjny i przeczytaj go",
          "Deweloper musi dać go bezpłatnie jeszcze przed umową rezerwacyjną. Opisuje inwestycję, jej stan prawny i okolicę.", "p", ""),
         ("grunt", "Sprawdź księgę wieczystą gruntu i hipotekę",
          "Jeśli grunt jest obciążony, poproś o zgodę banku na przeniesienie mieszkania bez hipoteki dewelopera. "
          "Deweloper musi ją mieć, zanim zacznie sprzedawać.", "p", ""),
         ("pozwolenie", "Zapytaj o pozwolenie na budowę i wcześniejsze inwestycje",
          "Sprawdź firmę w KRS i obejrzyj budynek, który już oddała.", "p", ""),
         ("powierniczy", "Ustal, jaki rachunek powierniczy prowadzi deweloper",
          "Z otwartego bank wypłaca pieniądze w miarę budowy, a z zamkniętego dopiero po przeniesieniu własności.", "p", ""),
         ("rezerwacja", "Jeśli rezerwujesz, podpisz umowę na piśmie",
          "Opłata to najwyżej 1% ceny i zalicza się na jej poczet. Wraca do Ciebie, jeśli bank odmówi kredytu z powodu "
          "zdolności. Czas rezerwacji powinien wystarczyć na decyzję banku.", "p", ""),
     )},
    {"id": "umowa", "name": {"w": "Podpisz umowę przedwstępną", "p": "Podpisz umowę deweloperską"},
     "when": "gdy znasz stan prawny i swoją zdolność",
     "stop": {"w": "Nie podpisuj umowy, która nie mówi, co z zadatkiem, gdy bank odmówi kredytu.",
              "p": "Nie podpisuj umowy, której treść różni się od prospektu albo od tego, co obiecano w biurze sprzedaży."},
     "items": (
         ("forma", "Wybierz formę: zwykła pisemna albo u notariusza",
          "Obie są ważne. Tylko po umowie u notariusza możesz żądać w sądzie, żeby sprzedaż doszła do skutku. Po zwykłej "
          "zostaje Ci zadatek albo odszkodowanie.", "w", ""),
         ("zadatek", "Zdecyduj: zadatek czy zaliczka",
          "Gdy Ty nie dotrzymasz umowy, zadatek przepada. Gdy sprzedający, możesz żądać dwa razy tyle. Zaliczka co do zasady "
          "wraca do kupującego. Strony mogą ustalić to inaczej.", "w", ""),
         ("klauzula", "Dopisz, że zadatek wraca, jeśli bank odmówi kredytu",
          "Bez takiego zapisu odmowa banku może oznaczać spór o zadatek. Ustal, ile odmów i z ilu banków wystarczy.", "w", "k"),
         ("termin", "Ustal termin umowy końcowej z zapasem na decyzję banku",
          "Dolicz czas na zebranie dokumentów, decyzję i podpisanie kredytu. Roszczenia z umowy przedwstępnej przedawniają "
          "się po roku od dnia, w którym miała być zawarta umowa końcowa.", "w", ""),
         ("zawartosc", "Spisz, co zostaje i kiedy dostaniesz klucze",
          "Wymień meble i sprzęt, piwnicę oraz miejsce postojowe. Dodaj dzień wydania kluczy i karę za opóźnienie.", "w", ""),
         ("roszczenie", "Przy umowie u notariusza wpisz roszczenie do księgi",
          "Wpis ostrzega innych kupujących i chroni Cię, gdyby sprzedający próbował sprzedać mieszkanie komuś innemu.", "w", ""),
         ("dew-projekt", "Poproś o projekt umowy i przeczytaj go w domu",
          "Umowa deweloperska musi być aktem notarialnym. Koszt notariusza i wpisów do księgi dzielicie po połowie.", "p", ""),
         ("dew-cena", "Sprawdź, czy i kiedy cena może się zmienić",
          "Zapytaj, co się stanie, gdy metraż po budowie wyjdzie inny niż w umowie.", "p", ""),
         ("dew-termin", "Sprawdź termin przeniesienia własności i kary za opóźnienie",
          "To inny dzień niż zakończenie budowy i odbiór kluczy.", "p", ""),
         ("dew-standard", "Sprawdź standard wykończenia, garaż i komórkę",
          "Liczy się to, co jest w umowie i załącznikach, a nie wizualizacja.", "p", ""),
         ("dew-wplaty", "Wpłacaj tylko na rachunek powierniczy z umowy",
          "Numer rachunku i harmonogram wpłat porównaj z umową przed każdym przelewem.", "p", ""),
     )},
    {"id": "kredyt", "name": "Załatw kredyt", "when": "zaraz po umowie", "loan": True,
     "stop": {"": "Nie podpisuj umowy kredytu, której projektu nie masz w ręku. Możesz o niego poprosić razem z decyzją."},
     "items": (
         ("wnioski", "Złóż wnioski w dwóch albo trzech bankach",
          "Jeden bank może odmówić albo zmienić warunki. Zachowaj potwierdzenia dat.", "", "k"),
         ("decyzja", "Pilnuj terminu decyzji",
          "Bank przekazuje decyzję w 21. dniu od otrzymania wniosku. Wcześniej może to zrobić, jeśli się zgodzisz. Przy "
          "niepełnych dokumentach sprawa zwykle się wydłuża.", "", "k"),
         ("porownaj", "Porównaj oferty, zanim zdecydujesz",
          "Decyzja wiąże bank co najmniej 14 dni i w tym czasie nie może Cię poganiać. Patrz na RRSO, ubezpieczenia i "
          "warunki obniżki marży.", "", "k"),
         ("nadplata", "Sprawdź koszt wcześniejszej spłaty",
          "Przy zmiennym oprocentowaniu bank może pobierać opłatę tylko przez pierwsze 36 miesięcy, najwyżej 3% spłacanej kwoty.", "", "k"),
         ("warunki", "Spisz, czego bank wymaga przed wypłatą",
          "Zwykle to ubezpieczenie mieszkania, wniosek o wpis hipoteki i potwierdzenie wkładu własnego.", "", "k"),
         ("odstapienie", "Pamiętaj o prawie do odstąpienia",
          "Od umowy kredytu możesz odstąpić w ciągu 14 dni bez podania przyczyny.", "", "k"),
     )},
    {"id": "akt", "name": {"w": "Podpisz akt notarialny", "p": "Odbierz mieszkanie i podpisz akt"},
     "when": {"w": "w dniu z umowy przedwstępnej", "p": "po zakończeniu budowy"},
     "stop": {"w": "Nie przelewaj całej ceny przed podpisaniem aktu. Sposób i termin zapłaty zapisuje się w akcie.",
              "p": "Nie podpisuj protokołu bez wad, jeśli je widzisz. Wpisz każdą, nawet drobną."},
     "items": (
         ("dew-odbior", "Umów odbiór i weź fachowca",
          "Odbiór jest przed przeniesieniem własności i odbywa się w Twojej obecności. Sprawdźcie ściany, okna, wentylację i metraż.", "p", ""),
         ("dew-protokol", "Wpisz wszystkie wady do protokołu",
          "Deweloper ma 14 dni na odpowiedź. Jeśli milczy, przyjmuje się, że wady uznał. Uznane ma usunąć w 30 dni od "
          "podpisania protokołu, a gdy nie zdąży, podać nowy termin z uzasadnieniem.", "p", ""),
         ("dew-istotna", "Przy poważnej wadzie możesz odmówić odbioru",
          "Możesz to zrobić, gdy wada jest istotna, a deweloper nie chce jej uznać w protokole. Skonsultuj się wtedy z "
          "prawnikiem albo rzeczoznawcą budowlanym.", "p", ""),
         ("projekt", "Poproś notariusza o projekt aktu kilka dni wcześniej",
          "Porównaj dane, cenę, numer księgi, piwnicę i miejsce postojowe. Notariusz ma obowiązek wyjaśnić Ci treść aktu.", "", ""),
         ("kw-dzis", "W dniu aktu sprawdź księgę jeszcze raz",
          "Od umowy przedwstępnej mogła się pojawić nowa wzmianka, hipoteka albo roszczenie.", "", ""),
         ("zaplata", "Ustal, jak i kiedy zapłacisz",
          "Możliwy jest przelew po podpisaniu aktu albo depozyt u notariusza. Jeśli sprzedający ma kredyt, część ceny "
          "trafia zwykle prosto do jego banku.", "w", ""),
         ("energia", "Odbierz świadectwo charakterystyki energetycznej",
          "Sprzedający przekazuje je przy akcie, a notariusz to odnotowuje. Nie możesz się go zrzec.", "", ""),
         ("pcc", "Przygotuj się na podatek PCC",
          "To 2% ceny, pobiera go notariusz. Nie płacisz, jeśli kupujesz pierwsze mieszkanie i spełniasz warunki. Powiedz "
          "o tym notariuszowi wcześniej.", "w", ""),
         ("wniosek-kw", "Upewnij się, że akt zawiera wniosek o wpis do księgi",
          "Notariusz wysyła go do sądu. Przy kredycie dochodzi wniosek o wpis hipoteki.", "", ""),
     )},
    {"id": "klucze", "name": "Odbierz klucze", "when": {"w": "w dniu wydania mieszkania", "p": "po podpisaniu aktu"},
     "stop": {"": "Nie odbieraj kluczy bez protokołu ze stanem liczników."},
     "items": (
         ("protokol", "Spiszcie protokół i zróbcie zdjęcia",
          "Zapiszcie stan prądu, gazu, wody i ciepła, listę wyposażenia i liczbę kluczy. Podpisują obie strony.", "", ""),
         ("zamki", "Wymień wkładki w zamkach", "Nie wiesz, kto ma dorobione klucze.", "w", ""),
         ("wydanie-wady", "Zapisz datę wydania mieszkania",
          "Od niej biegnie pięć lat odpowiedzialności sprzedającego za wady. W umowie między osobami prywatnymi można ją "
          "wyłączyć, ale nie działa to, gdy wadę podstępnie zatajono.", "w", ""),
         ("dew-rekojmia", "Zapisz datę wydania mieszkania",
          "Od niej biegnie pięć lat odpowiedzialności dewelopera za wady.", "p", ""),
     )},
    {"id": "potem", "name": "Dokończ sprawy po zakupie", "when": "pierwsze dwa tygodnie",
     "stop": {"": "Nie odkładaj informacji do urzędu gminy. Termin jest krótki, a zgłoszenie jest obowiązkowe."},
     "items": (
         ("in1", "Złóż informację o podatku od nieruchomości (IN-1)",
          "Masz na to 14 dni. Formularz składasz w urzędzie gminy, w której jest mieszkanie.", "", ""),
         ("media", "Podpisz umowy na prąd i gaz", "Dołącz protokół ze stanem liczników.", "", ""),
         ("wspolnota", "Zgłoś się do wspólnoty albo spółdzielni",
          "Podaj datę zakupu i liczbę mieszkańców. Od tego zależą zaliczki i opłata za śmieci.", "", ""),
         ("polisa", "Sprawdź ubezpieczenie mieszkania", "Bank zwykle wymaga polisy z przelewem praw na niego.", "", "k"),
         ("wpis", "Sprawdź, czy sąd wpisał Cię do księgi wieczystej",
          "Zajrzyj do księgi po kilku tygodniach. Sprawdź też, czy zniknęła hipoteka sprzedającego.", "", ""),
         ("dokumenty", "Zachowaj akt, umowy i faktury za remont",
          "Mogą się przydać przy sprzedaży i rozliczeniu podatku.", "", ""),
     )},
)

LAWS = (
    ("Kodeks cywilny", "art. 158, 389, 390, 394, 558 i 568", "https://lexlege.pb.pl/kodeks-cywilny/art-394/"),
    ("Ustawa o księgach wieczystych i hipotece", "art. 5, 6, 8 i 17",
     "https://lexlege.pb.pl/ustawa-o-ksiegach-wieczystych-i-hipotece/art-8/"),
    ("Ustawa deweloperska", "art. 21, 25, 29–34, 40, 41 i 43", "https://eli.gov.pl/eli/DU/2021/1177/ogl"),
    ("Ustawa o kredycie hipotecznym", "art. 14, 40 i 42", "https://eli.gov.pl/eli/DU/2017/819/ogl"),
    ("Ustawa o PCC", "art. 7 i art. 9 pkt 17",
     "https://lexlege.pb.pl/ustawa-o-podatku-od-czynnosci-cywilnoprawnych/art-9/"),
    ("Ustawa o charakterystyce energetycznej budynków", "art. 11",
     "https://lexlege.pb.pl/ustawa-o-charakterystyce-energetycznej-budynkow/art-11/"),
    ("Podatek od nieruchomości na gov.pl", "IN-1, 14 dni", "https://www.gov.pl/web/gov/zaplac-podatek-od-nieruchomosci"),
)

FAQ = [
    {"q": "Czym różni się zadatek od zaliczki?",
     "a": "Zadatek zabezpiecza umowę. Jeśli nie dotrzymasz jej Ty, sprzedający może go zatrzymać. Jeśli nie dotrzyma jej "
          "sprzedający, możesz żądać dwa razy tyle. Gdy nikt nie zawinił, zadatek wraca. Zaliczka to część ceny wpłacona "
          "wcześniej i co do zasady wraca, gdy umowa upadnie."},
    {"q": "Czy umowa przedwstępna musi być u notariusza?",
     "a": "Nie, przy zakupie od osoby prywatnej wystarczy umowa pisemna. Umowa u notariusza daje więcej: możesz żądać w "
          "sądzie zawarcia umowy sprzedaży i wpisać swoje roszczenie do księgi wieczystej. Umowa deweloperska musi być "
          "aktem notarialnym."},
    {"q": "Ile czeka się na decyzję kredytową?",
     "a": "Bank przekazuje ją w 21. dniu od otrzymania wniosku, a za Twoją zgodą wcześniej. Przy brakach w dokumentach trwa "
          "to zwykle dłużej, dlatego w umowie przedwstępnej zostaw zapas."},
    {"q": "Czy można kupić mieszkanie z hipoteką sprzedającego?",
     "a": "Tak, to częsta sytuacja. Potrzebne jest zaświadczenie z banku sprzedającego o kwocie do spłaty i zgodzie na "
          "wykreślenie hipoteki. Część ceny trafia wtedy zwykle prosto do tego banku. Szczegóły ustal z notariuszem."},
]


def _pick(value, market):
    return value if isinstance(value, str) else value.get(market, value.get("", ""))


def stages():
    """Etapy z oboma wariantami rynku. Serwer pokazuje rynek wtórny z kredytem, resztę przełącza formalnosci.js."""
    out = []
    for s in STAGES:
        both = {k: {m: _pick(s[k], m) for m in "wp"} for k in ("name", "when", "stop")}
        out.append({"id": s["id"], "loan": s.get("loan", False), **both,
                    "items": [{"k": k, "t": t, "d": d, "m": m, "loan": bool(loan), "off": m == "p"}
                              for k, t, d, m, loan in s["items"]]})
    return out
