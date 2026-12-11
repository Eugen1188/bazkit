"""Kuratierte Startinhalte für die klar gekennzeichneten Bazkit-Profile."""


EDITORIAL_PROFILES = (
    {
        "username": "bazkit-alltagskueche",
        "email": "alltagskueche@redaktion.bazkit.local",
        "display_name": "Bazkit Alltagsküche",
    },
    {
        "username": "bazkit-veggie",
        "email": "veggie@redaktion.bazkit.local",
        "display_name": "Bazkit Veggie",
    },
    {
        "username": "bazkit-weltkueche",
        "email": "weltkueche@redaktion.bazkit.local",
        "display_name": "Bazkit Weltküche",
    },
    {
        "username": "bazkit-backstube",
        "email": "backstube@redaktion.bazkit.local",
        # Interner Name bleibt, das Profil zeigt jetzt schnelle Alltagsgerichte.
        "display_name": "Bazkit Schnelle Küche",
    },
)


EDITORIAL_RECIPES = (
    {
        "profile": "bazkit-alltagskueche",
        "name": "Cremige Kartoffel-Möhren-Suppe",
        "description": "Eine unkomplizierte, wärmende Gemüsesuppe für den Feierabend.",
        "servings": 4,
        "preparation_time": 40,
        "category": "dinner",
        "instructions": (
            "1. Kartoffeln, Möhren und Zwiebel schälen und grob würfeln.\n"
            "2. Rapsöl in einem großen Topf erhitzen, Zwiebel und Knoblauch darin glasig dünsten.\n"
            "3. Kartoffeln und Möhren zugeben, knapp mit Wasser bedecken und 25 Minuten weich kochen.\n"
            "4. Die Suppe fein pürieren, Sahne einrühren und mit Salz abschmecken."
        ),
        "notes": "Mit frischen Kräutern oder gerösteten Brotwürfeln servieren.",
        "ingredients": (
            ("Kartoffel", "600", "g", "geschält"),
            ("Karotte", "300", "g", "geschält"),
            ("Zwiebel", "120", "g", "grob gewürfelt"),
            ("Knoblauch", "10", "g", "fein gehackt"),
            ("Rapsöl", "15", "ml", ""),
            ("Sahne", "150", "ml", ""),
            ("Salz", "5", "g", "nach Geschmack"),
        ),
    },
    {
        "profile": "bazkit-alltagskueche",
        "name": "One-Pot-Tomatenpasta mit Spinat",
        "description": "Cremige Tomatenpasta aus nur einem Topf – schnell und familientauglich.",
        "servings": 4,
        "preparation_time": 30,
        "category": "dinner",
        "instructions": (
            "1. Zwiebel und Knoblauch fein hacken und im Olivenöl kurz anschwitzen.\n"
            "2. Dosentomaten, Nudeln und 500 ml Wasser zugeben und aufkochen.\n"
            "3. Unter regelmäßigem Rühren 12 bis 15 Minuten köcheln, bis die Nudeln gar sind.\n"
            "4. Spinat unterheben, zusammenfallen lassen und mit Parmesan servieren."
        ),
        "notes": "Falls die Pasta zu trocken wird, schluckweise Wasser ergänzen.",
        "ingredients": (
            ("Nudeln", "320", "g", "kurze Nudelform"),
            ("Dosentomaten", "500", "g", "gehackt"),
            ("Zwiebel", "100", "g", "fein gewürfelt"),
            ("Knoblauch", "10", "g", "fein gehackt"),
            ("Spinat", "150", "g", "frisch oder tiefgekühlt"),
            ("Parmesan", "60", "g", "frisch gerieben"),
            ("Olivenöl", "15", "ml", ""),
        ),
    },
    {
        "profile": "bazkit-alltagskueche",
        "name": "Hähnchen-Gemüse-Blech",
        "description": "Saftiges Hähnchen und buntes Ofengemüse mit wenig Abwasch.",
        "servings": 4,
        "preparation_time": 50,
        "category": "dinner",
        "instructions": (
            "1. Backofen auf 210 °C Ober-/Unterhitze vorheizen.\n"
            "2. Kartoffeln klein schneiden und mit Olivenöl auf einem Blech verteilen. 15 Minuten vorgaren.\n"
            "3. Hähnchen, Brokkoli und Paprika ergänzen, salzen und alles gut vermengen.\n"
            "4. Weitere 25 Minuten backen, bis das Hähnchen durchgegart und das Gemüse gebräunt ist."
        ),
        "notes": "Für gleichmäßiges Garen die Kartoffelstücke nicht zu groß schneiden.",
        "ingredients": (
            ("Hähnchenbrust", "600", "g", "in mundgerechten Stücken"),
            ("Kartoffel", "700", "g", "in kleinen Spalten"),
            ("Brokkoli", "350", "g", "in Röschen"),
            ("Paprika rot", "250", "g", "in Streifen"),
            ("Olivenöl", "30", "ml", ""),
            ("Salz", "5", "g", "nach Geschmack"),
        ),
    },
    {
        "profile": "bazkit-veggie",
        "name": "Rote-Linsen-Dal mit Spinat",
        "description": "Würzig, cremig und in einer halben Stunde auf dem Tisch.",
        "servings": 4,
        "preparation_time": 35,
        "category": "dinner",
        "instructions": (
            "1. Zwiebel und Knoblauch fein hacken und im Rapsöl glasig dünsten.\n"
            "2. Linsen, Dosentomaten und Kokosmilch zugeben und 20 Minuten sanft köcheln.\n"
            "3. Zwischendurch umrühren und bei Bedarf etwas Wasser ergänzen.\n"
            "4. Spinat unterheben, fünf Minuten ziehen lassen und mit Salz abschmecken."
        ),
        "notes": "Dazu passen Reis, Fladenbrot oder ein Klecks Naturjoghurt.",
        "ingredients": (
            ("Rote Linsen", "300", "g", "abgespült"),
            ("Dosentomaten", "400", "g", "gehackt"),
            ("Kokosmilch", "400", "ml", ""),
            ("Spinat", "200", "g", ""),
            ("Zwiebel", "120", "g", "fein gewürfelt"),
            ("Knoblauch", "10", "g", "fein gehackt"),
            ("Rapsöl", "15", "ml", ""),
        ),
    },
    {
        "profile": "bazkit-veggie",
        "name": "Mediterraner Kichererbsensalat",
        "description": "Ein frischer, sättigender Salat für Mittagspause oder Picknick.",
        "servings": 4,
        "preparation_time": 20,
        "category": "lunch",
        "instructions": (
            "1. Kichererbsen abspülen und gründlich abtropfen lassen.\n"
            "2. Gurke, Tomaten und Paprika würfeln, Feta zerbröseln.\n"
            "3. Zitronensaft mit Olivenöl verrühren und über die Zutaten geben.\n"
            "4. Alles behutsam vermengen und vor dem Servieren zehn Minuten ziehen lassen."
        ),
        "notes": "Der Salat hält sich gut verschlossen bis zum nächsten Tag im Kühlschrank.",
        "ingredients": (
            ("Kichererbsen", "480", "g", "abgetropft"),
            ("Gurke", "300", "g", "gewürfelt"),
            ("Tomate", "300", "g", "gewürfelt"),
            ("Paprika rot", "200", "g", "gewürfelt"),
            ("Feta", "180", "g", "zerbröselt"),
            ("Zitronensaft", "40", "ml", "frisch gepresst"),
            ("Olivenöl", "30", "ml", ""),
        ),
    },
    {
        "profile": "bazkit-veggie",
        "name": "Pilzrisotto mit Parmesan",
        "description": "Cremiges Risotto mit gebratenen Champignons und frischem Spinat.",
        "servings": 4,
        "preparation_time": 40,
        "category": "dinner",
        "instructions": (
            "1. Champignons in Scheiben schneiden und in der Hälfte der Butter kräftig anbraten. Herausnehmen.\n"
            "2. Zwiebel in der restlichen Butter glasig dünsten, Reis zugeben und kurz mitrösten.\n"
            "3. Nach und nach heißes Wasser zugießen und dabei regelmäßig rühren, bis der Reis cremig ist.\n"
            "4. Champignons, Spinat und Parmesan unterheben und sofort servieren."
        ),
        "notes": "Die Flüssigkeit immer erst nachgießen, wenn der Reis sie fast aufgenommen hat.",
        "ingredients": (
            ("Reis", "320", "g", "am besten Rundkornreis"),
            ("Champignon", "400", "g", "in Scheiben"),
            ("Zwiebel", "100", "g", "fein gewürfelt"),
            ("Spinat", "120", "g", ""),
            ("Parmesan", "80", "g", "frisch gerieben"),
            ("Butter", "40", "g", ""),
        ),
    },
    {
        "profile": "bazkit-weltkueche",
        "name": "Teriyaki-Lachs mit Brokkoli",
        "description": "Lachs in einer glänzenden japanisch inspirierten Sauce mit Reis und Brokkoli.",
        "servings": 4,
        "preparation_time": 35,
        "category": "dinner",
        "instructions": (
            "1. Reis nach Packungsangabe garen und Brokkoli bissfest dämpfen.\n"
            "2. Helle Sojasauce, Sake und Honig in einer Pfanne zwei Minuten einkochen.\n"
            "3. Lachs einlegen und je nach Dicke drei bis fünf Minuten pro Seite garen.\n"
            "4. Sauce über den Lachs geben und zusammen mit Reis und Brokkoli anrichten."
        ),
        "notes": "Die Sauce nur sanft reduzieren, damit sie nicht zu salzig wird.",
        "ingredients": (
            ("Lachs", "600", "g", "in vier Portionen"),
            ("Reis", "300", "g", ""),
            ("Brokkoli", "400", "g", "in Röschen"),
            ("Helle Sojasauce", "60", "ml", ""),
            ("Sake", "40", "ml", "Koch-Sake"),
            ("Honig", "30", "g", ""),
        ),
    },
    {
        "profile": "bazkit-weltkueche",
        "name": "Tofu-Gemüse-Wok mit dunkler Sojasauce",
        "description": "Knuspriger Tofu und knackiges Gemüse mit einer aromatischen Woksauce.",
        "servings": 4,
        "preparation_time": 30,
        "category": "dinner",
        "instructions": (
            "1. Tofu trocken tupfen, würfeln und im Rapsöl rundherum goldbraun braten.\n"
            "2. Paprika und Brokkoli zugeben und bei hoher Hitze vier Minuten mitbraten.\n"
            "3. Helle und dunkle Sojasauce mit Sesamöl verrühren und in den Wok geben.\n"
            "4. Kurz durchschwenken und mit frisch gekochtem Reis servieren."
        ),
        "notes": "Dunkle Sojasauce sorgt für Farbe, helle Sojasauce für die Würze.",
        "ingredients": (
            ("Tofu", "400", "g", "fest"),
            ("Reis", "300", "g", ""),
            ("Brokkoli", "300", "g", "in kleinen Röschen"),
            ("Paprika rot", "250", "g", "in Streifen"),
            ("Helle Sojasauce", "35", "ml", ""),
            ("Dunkle Sojasauce", "20", "ml", ""),
            ("Geröstetes Sesamöl", "10", "ml", ""),
            ("Rapsöl", "15", "ml", "zum Braten"),
        ),
    },
    {
        "profile": "bazkit-weltkueche",
        "name": "Shakshuka mit Feta",
        "description": "Eier in würziger Tomaten-Paprika-Sauce – ideal zum Teilen.",
        "servings": 4,
        "preparation_time": 35,
        "category": "dinner",
        "instructions": (
            "1. Zwiebel und Paprika würfeln und im Olivenöl acht Minuten weich braten.\n"
            "2. Knoblauch und Dosentomaten zugeben und die Sauce zehn Minuten einkochen.\n"
            "3. Vier Mulden formen, Eier hineinschlagen und zugedeckt sechs bis acht Minuten stocken lassen.\n"
            "4. Feta darüberbröseln und direkt aus der Pfanne servieren."
        ),
        "notes": "Mit Brot servieren, um die Tomatensauce aufzunehmen.",
        "ingredients": (
            ("Dosentomaten", "800", "g", "gehackt"),
            ("Ei", "4", "Stück", ""),
            ("Paprika rot", "250", "g", "gewürfelt"),
            ("Zwiebel", "120", "g", "gewürfelt"),
            ("Knoblauch", "10", "g", "fein gehackt"),
            ("Feta", "150", "g", ""),
            ("Olivenöl", "20", "ml", ""),
        ),
    },
    {
        "profile": "bazkit-backstube",
        "name": "Overnight Oats mit Beeren",
        "description": "Am Abend vorbereitet, morgens fertig: cremiges Frühstück aus dem Kühlschrank.",
        "servings": 2,
        "preparation_time": 10,
        "category": "breakfast",
        "instructions": (
            "1. Haferflocken, Chiasamen, Milch und Joghurt in einer Schüssel verrühren.\n"
            "2. Mit Honig süßen und auf zwei Gläser verteilen.\n"
            "3. Abgedeckt über Nacht, mindestens aber 4 Stunden, in den Kühlschrank stellen.\n"
            "4. Vor dem Servieren durchrühren und mit Beeren belegen."
        ),
        "notes": "Hält sich im Kühlschrank zwei Tage – praktisch zum Vorbereiten.",
        "ingredients": (
            ("Haferflocken", "100", "g", ""),
            ("Chiasamen", "20", "g", ""),
            ("Milch", "250", "ml", ""),
            ("Naturjoghurt", "150", "g", ""),
            ("Honig", "20", "g", "nach Geschmack"),
            ("Heidelbeere", "100", "g", ""),
            ("Erdbeere", "100", "g", "geviertelt"),
        ),
        "image_prompt": (
            "Two glass jars of creamy overnight oats layered with yogurt, topped with fresh "
            "blueberries and strawberries"
        ),
    },
    {
        "profile": "bazkit-backstube",
        "name": "Chili con Carne mit Kidneybohnen",
        "description": "Würziger Eintopf mit Hackfleisch, Bohnen und Mais – lässt sich gut vorkochen.",
        "servings": 4,
        "preparation_time": 50,
        "category": "dinner",
        "instructions": (
            "1. Zwiebel und Knoblauch fein würfeln, Paprika in kleine Stücke schneiden.\n"
            "2. Hackfleisch in Olivenöl krümelig anbraten, Zwiebel und Knoblauch kurz mitbraten.\n"
            "3. Tomatenmark, Kreuzkümmel, Paprika- und Chilipulver einrühren und eine Minute rösten.\n"
            "4. Passierte Tomaten und Paprika zugeben und 20 Minuten offen köcheln lassen.\n"
            "5. Kidneybohnen und Mais abspülen, unterrühren und weitere 10 Minuten köcheln. Mit Salz abschmecken."
        ),
        "notes": "Schmeckt am nächsten Tag noch besser. Dazu passen Reis, Brot oder ein Klecks Joghurt.",
        "ingredients": (
            ("Rinderhackfleisch", "500", "g", ""),
            ("Zwiebel", "150", "g", "fein gewürfelt"),
            ("Knoblauch", "10", "g", "fein gehackt"),
            ("Paprika", "200", "g", "gewürfelt"),
            ("Passierte Tomaten", "500", "ml", ""),
            ("Tomatenmark", "30", "g", ""),
            ("Kidneybohnen", "250", "g", "abgetropft"),
            ("Mais", "150", "g", "abgetropft"),
            ("Olivenöl", "15", "ml", ""),
            ("Kreuzkümmel", "3", "g", "gemahlen"),
            ("Paprikapulver", "5", "g", "edelsüß"),
            ("Chilipulver", "2", "g", "nach Geschmack"),
            ("Salz", "6", "g", "nach Geschmack"),
        ),
        "image_prompt": (
            "A rustic bowl of hearty chili con carne with kidney beans, corn and minced beef "
            "in a rich tomato sauce, a spoonful of yogurt on top"
        ),
    },
    {
        "profile": "bazkit-backstube",
        "name": "Hähnchen-Wraps mit Joghurt-Dip",
        "description": "Knackige Wraps mit gebratenem Hähnchen und frischem Gemüse – auch gut für die Mittagspause.",
        "servings": 4,
        "preparation_time": 25,
        "category": "lunch",
        "instructions": (
            "1. Hähnchenbrust in Streifen schneiden, mit Paprikapulver und Salz würzen und in Olivenöl 6–8 Minuten braten.\n"
            "2. Gurke fein reiben, ausdrücken und mit Joghurt, Knoblauch und gehackter Minze verrühren.\n"
            "3. Salat in Streifen schneiden, Tomaten würfeln.\n"
            "4. Tortillas kurz in einer trockenen Pfanne erwärmen, mit Dip bestreichen, mit Salat, Tomaten und Hähnchen belegen und einrollen."
        ),
        "notes": "Für die Brotdose die Wraps fest in Backpapier einwickeln und den Dip separat mitnehmen.",
        "ingredients": (
            ("Weizentortilla", "4", "Stück", ""),
            ("Hähnchenbrust", "400", "g", "in Streifen"),
            ("Naturjoghurt", "200", "g", ""),
            ("Gurke", "150", "g", ""),
            ("Eisbergsalat", "120", "g", ""),
            ("Tomate", "200", "g", "gewürfelt"),
            ("Knoblauch", "5", "g", ""),
            ("Minze", "5", "g", "gehackt"),
            ("Olivenöl", "10", "ml", ""),
            ("Paprikapulver", "4", "g", ""),
            ("Salz", "4", "g", ""),
        ),
        "image_prompt": (
            "Chicken wraps cut in half showing grilled chicken strips, lettuce and tomato, "
            "with a small bowl of cucumber yogurt dip"
        ),
    },
    {
        "profile": "bazkit-backstube",
        "name": "Gefüllte Paprika mit Reis und Mozzarella",
        "description": "Ofengemüse für die ganze Familie: Paprikaschoten mit würziger Reisfüllung.",
        "servings": 4,
        "preparation_time": 55,
        "category": "dinner",
        "instructions": (
            "1. Reis nach Packungsangabe in Gemüsebrühe garen.\n"
            "2. Backofen auf 200 °C Ober-/Unterhitze vorheizen.\n"
            "3. Paprika halbieren und entkernen, die Hälften in eine Auflaufform legen.\n"
            "4. Zwiebel würfeln und in Olivenöl glasig dünsten, mit Reis, Mais, Tomatenwürfeln und Petersilie mischen und würzen.\n"
            "5. Füllung in die Paprika geben, mit Mozzarella belegen und 25 Minuten überbacken."
        ),
        "notes": "Wer mag, mischt 200 g angebratenes Hackfleisch unter die Füllung.",
        "ingredients": (
            ("Paprika", "800", "g", "4 große Schoten"),
            ("Reis", "150", "g", "ungekocht"),
            ("Gemüsebrühe", "350", "ml", ""),
            ("Zwiebel", "100", "g", ""),
            ("Mais", "140", "g", "abgetropft"),
            ("Tomate", "200", "g", "gewürfelt"),
            ("Mozzarella", "125", "g", "in Scheiben"),
            ("Petersilie", "10", "g", "gehackt"),
            ("Olivenöl", "10", "ml", ""),
            ("Paprikapulver", "3", "g", ""),
            ("Salz", "4", "g", ""),
        ),
        "image_prompt": (
            "Oven-baked halved bell peppers stuffed with rice, corn and tomato, topped with "
            "melted golden mozzarella in a baking dish"
        ),
    },
)
