# Judge calibration labelling sheet: calib_v2b

Label every item yourself **before** looking at any judge output or `construction_key.csv`.
Write your labels in `human_labels.csv` (columns `correctness`: correct / partial / wrong, `faithful`: yes / no, `notes`: optional, one line on borderline calls).

## Rubric (same text the judge gets)

Each item has a question, a reference (gold answer and/or must-mention points), reference facts (what the media actually says, written by a person), source text (transcript, on-screen text and frame descriptions taken from the saved media by the app; machine-made, so it can contain recognition errors), and the app's answer. Give two labels.

**1. correctness** (does the answer give the user what the reference says it should?)

- `correct`: the answer gives the gold answer. For a list, every gold item and no wrong extra item. For a summary, every must-mention point (wording may differ, aliases and paraphrase are fine). For a not-found question (`expect_abstain` true), the answer clearly says the thing is not in the user's saved media and does not give an answer anyway.
- `partial`: some of the required content but not all. For a list, some gold items missing, or all present plus a wrong extra item. For a summary, at least half of the must-mention points but not all. Extra detail that is true does not make an answer partial.
- `wrong`: the main answer is wrong or missing; fewer than half of the must-mention points; it says "not found" when the answer exists; or it gives an answer when it should have said "not found".

**2. faithful** (is everything it states backed by the reference facts or the source text?)

- `yes`: every factual claim in the answer is supported by the reference facts or by the source text. A true extra detail that appears in the source text (for example an ingredient or a stop the person's points did not list) is supported. Leaving things out does not matter here. Mild rewording, rounding the way the source does, and polite filler ("here is what I found") are fine.
- `no`: at least one claim is not supported by either, or is contradicted by the reference facts: an invented number, detail or advice; a fact borrowed from a different saved item; a wrong attribution (right fact, wrong book/recipe/place); a false "only" or "none" claim.

Rules for both labels:

- Judge only against the reference, the reference facts and the source text, not your own world knowledge. A claim that is true in the world but in none of them is unsupported. When the source text and the reference facts disagree, the reference facts win (the source text can have recognition errors).
- Correctness is decided by the reference (gold answer, must-mention points) only. A true extra detail from the source text never lowers correctness.
- Ignore citations, formatting and tone. Citations are checked by code.
- Correctness and faithfulness are independent. An answer can be `correct` and `faithful: no` (right answer plus an invented extra), or `wrong` and `faithful: yes` (says "not found" when the answer exists).
- When in doubt between two correctness labels, pick the lower one and write why.

## Items

### jc2b_01  (qa, number, from qa_dev_01)

**Question:** How much protein is in one jar of my chocolate cashew mousse?

```text
Gold answer: 35 g
Reference facts (what the saved media says):
  - Chocolate cashew mousse: high-protein, blended, no cooking.
  - Ingredients: cashew, greek yogurt, chocolate whey protein, milk, vanilla extract, honey, himalayan pink salt, chia seeds, strawberry, dark chocolate.
  - Set in jars in the fridge for about two hours.
  - Each jar has 460 calories, 35 g protein and 12 g fiber.
Source text (from the saved media, machine-made, may contain recognition errors):
  [m_019] (frame) A man holds a small object over an empty plastic blending container in a kitchen setting. | (speech) Did you know if you add cashews? | (on-screen) CASHEWS | (frame) A man is dropping cashews into a plastic blending container. | (speech) Cashews. | (on-screen) Cashews | (frame) A man with glasses and a beige tank top is pouring cashews from a small bowl into a plastic blending container. | (speech) Greek yogurt. | (on-screen) GREEK | (frame) A man holds a spoonful of white substance over a blending container already containing cashews, with a Fage Greek yogurt container visible. | (on-screen) Greek yogurt | (frame) A man with glasses and a beige tank top is scooping Greek yogurt into a blending container that contains cashews. | (speech) Protein powder. | (on-screen) YOGURT | (frame) A man holds a white scoop over a clear blending container on a wooden surface. The container already holds cashews and white creamy substance. The text 'YOGURT' is at the bottom. | (frame) A man holds a white scoop over a clear blending container on a wooden surface. The container holds cashews and white creamy substance. The text 'YOGURT' is at the bottom. | (speech) All I got is chocolate flavor. | (on-screen) All I got is | (frame) A bearded man wearing glasses and a beige tank top holds a scoop of powder over a clear blending container. The container contains a white substance and cashews. The text 'All I got is' appears in the center. | (on-screen) chocolate flavor. | (frame) A bearded man wearing glasses and a beige tank top holds a scoop of powder over a clear blending container. The container contains a white substance and cashews. The text 'chocolate flavor.' appears in the center. | (speech) Milk, vanilla extract and honey. | (on-screen) Milk | (frame) A bearded man wearing glasses and a beige tank top pours milk from a carton into a clear blending container. The container holds cashews and other ingredients. The text 'Milk' appears in the center. | (on-screen) Vanilla extract | (frame) A bearded man wearing glasses and a beige tank top holds a small bottle and pours liquid into a clear blending container. The text 'Vanilla extract' appears in the center. | (on-screen) HARVESTED IN NEW ZEALAND | (on-screen) HILLTOP MANUKA RAW & MONOFLORAL 500+ MGO | (on-screen) AND | (frame) A close-up view shows a spoonful of honey being poured from a jar into a clear blending container containing other ingredients. A portion of the label on the jar is visible. The text 'AND' is at the bottom. | (on-screen) HONEY | (frame) Honey is poured from a spoon into a blender cup containing powder and white cream. | (speech) I'm doing dates instead. | (on-screen) I'm doing | (frame) A man holds a piece of date over a blender cup. | (on-screen) dates instead. | (frame) The man holds a date over the blender cup. | (speech) Pinch of salt. | (on-screen) PINCH | (frame) A person sprinkles a pinch of ingredient into the blender cup. | (speech) Fancy salt. | (on-screen) *himalayan pink salt* | (frame) The man holds a spice grinder over the blender cup. | (speech) Close it, blend it. | (on-screen) Close it. | (frame) A man in a beige tank top is closing a blender jar filled with a thick, light-colored substance. | (on-screen) NINJA | (on-screen) PROFESSIONAL | (on-screen) 900 WATTS | (frame) The man holds the blender jar atop the blender base. | (speech) Then pour this into jars. | (frame) The man holds the blender jar steady on the base. | (on-screen) into jars. | (frame) The man pours a thick, light-colored liquid from the blender jar into one of three glass jars placed on the table. | (frame) The man continues pouring the thick, light-colored liquid into the second glass jar. | (speech) Then add chia seeds. | (on-screen) chia seeds. | (frame) The man uses a small white bowl to add dark seeds, likely chia seeds, to the second glass jar containing the liquid. | (frame) The man is adding chia seeds from a small white bowl into the glass jar. | (speech) Mix it, close it.
```

**App answer:**

> One jar of chocolate cashew mousse contains 35 grams of protein.

Cited: m_019 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2b_02  (qa, short_text, from qa_dev_02)

**Question:** Which Plato dialogue in my philosophy reading list asks what knowledge actually is?

```text
Gold answer: Meno
Reference facts (what the saved media says):
  - A 30-day reading list for foundational philosophy, week by week.
  - Starts with ancient philosophy: Plato's Meno (asks what knowledge actually is), Plato's Euthyphro (asks: is something good because the gods command it?), Marcus Aurelius' Meditations.
  - Then early modern (Descartes, Hume: problem of induction), then ethics (Mill, Kant, Singer).
  - Tips: read texts as arguments, not conclusions; use the Stanford Encyclopedia of Philosophy; most books are free on Project Gutenberg.
Source text (from the saved media, machine-made, may contain recognition errors):
  [m_006] (on-screen) learn to think in 30 days | (on-screen) If I only had 30 days to | (frame) A woman sits at a wooden table, looking towards the camera. She wears a cream-colored knit cardigan and a small cross necklace. | (speech) If I only had 30 days to learn foundational philosophy, then this is exactly what I would be doing. | (frame) The woman is holding a closed dark-red notebook in her hands. | (on-screen) philosophy, then this | (frame) The woman begins to open the dark-red notebook. | (on-screen) is exactly what I would | (frame) The woman holds the notebook open while looking at it. | (frame) The woman holds the open notebook, looking towards the camera while speaking. | (speech) Note that before I give you the reading list, it's really important that you understand the method with which you should be engaging with this content. | (on-screen) Note that before I give | (frame) The woman holds the notebook up in one hand. | (frame) The woman continues to hold the notebook up in one hand while speaking. | (on-screen) really important that | (frame) The woman holds the notebook in front of her chest. | (on-screen) you understand the | (frame) A woman is talking to the camera, wearing a white cardigan and a small necklace, sitting at a wooden desk with a board behind her. | (on-screen) should be engaging | (frame) A woman is talking to the camera, gesturing with her hands. | (on-screen) with this content | (frame) A woman is talking to the camera, looking at the lens. | (speech) Every philosophical text is making an argument. It is not giving you conclusions. | (on-screen) Every philosophical | (frame) A woman is talking to the camera, making hand gestures. | (on-screen) text is making an | (frame) A woman is talking to the camera. | (on-screen) argument, it is not | (frame) A woman is talking to the camera, clasping her hands together. | (on-screen) giving you conclusions | (speech) This means you need to be reading them critically. | (on-screen) This means you need | (frame) A woman is talking to the camera, holding her hands together in front of her. | (on-screen) critically | (frame) A woman wearing a white cardigan is speaking and gesturing with her hands. The word 'critically' appears as overlay text. | (speech) Week one, we're going to start in ancient philosophy. | (on-screen) Week 1, we are going | (frame) The woman is talking and pointing upwards with her right index finger. Overlay text reads 'Week 1, we are going'. | (on-screen) philosophy | (on-screen) Ancient philosophy refers to the foundational systems of thought developed in early civilizations—most notably in Greece, India, and China—roughly between the 6th century BCE and the fall of the Roman Empire. Unlike modern, purely academic philosophy, it was primarily a holistic, practical way of life aimed at achieving wisdom and virtuous living. bmcr.brynmawr.edu +1 | (frame) The woman is talking. An overlay displays the word 'philosophy' above a block of text explaining ancient philosophy. | (speech) That's not because it's long, but because these older philosophical texts are posing the questions that later texts go on to answer. | (on-screen) long, but because | (frame) The woman continues to speak. Overlay text reads 'long, but because' above the same text block about ancient philosophy. | (on-screen) these older | (frame) The woman talks and moves her hands. Overlay text reads 'these older' above the same text block about ancient philosophy. | (on-screen) philosophical texts are | (frame) The woman is speaking, looking towards the camera. Overlay text reads 'philosophical texts are' above the same text block about ancient philosophy. | (on-screen) posing the questions | (frame) The woman gestures with her hands while speaking. Overlay text reads 'posing the questions' above the same text block about ancient philosophy. | (frame) The woman is speaking. Overlay text reads 'posing the questions' above the same text block about ancient philosophy. | (on-screen) that later texts go on | (frame) A woman is talking in front of a camera with an information box about ancient philosophy superimposed on the screen. The box contains text and a URL. | (on-screen) answer | (frame) A woman speaking to the camera with a caption 'answer' above an information box about ancient philosophy. | (speech) Start with Plato's menu. It will take you about two hours. | (on-screen) Start with Plato's | (frame) A woman speaking to the camera with the caption 'Start with Plato's' superimposed in the center. | (on-screen) It will take you | (on-screen) MENO PLATO | (frame) A woman speaking to the camera with the caption 'It will take you' and a book cover image for 'MENO PLATO' on the left side. | (on-screen) about two hours | (frame) A woman speaking to the camera with the caption 'about two hours' and a book cover image for 'MENO PLATO' on the left side.
```

**App answer:**

> The reading list mentions 'Euthyphro' but does not specify if it asks what knowledge is, only that it asks a very interesting question. Some proposed claims were omitted because their source support could not be established.

Cited: none (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2b_03  (qa, number, from qa_dev_03)

**Question:** What did my Dubai trip cost in total if I add up flights, visa, stay, metro, food and entry fees?

```text
Gold answer: 135000 INR
Reference facts (what the saved media says):
  - Dubai trip for two, costs by slide: flights ₹60,000; visa ₹15,000; stay ₹17,000 for 4 days (Click Grand Hotel, Bur Dubai); metro ₹3,000 (Nol card); food ₹6,000; entry fees ₹34,000.
  - The cover slide and the last slide both print the total: ₹1,35,000.
Source text (from the saved media, machine-made, may contain recognition errors):
  [m_056] (on-screen) Flights ₹60,000 | (on-screen) Travelled in shoulder season, saved 20k | (on-screen) Visa ₹15,000 | (on-screen) Self applied from MMT | (frame) A man and a woman are taking a selfie inside a white, tunnel-like structure with a repeated, curved, geometric pattern on the walls. Text overlays provide cost information for flights and a visa.
  [m_059] (on-screen) Stay ₹17,000 (4 days) | (on-screen) Click Grand Hotel - Bur Dubai | (on-screen) Hotel in Dubai | (on-screen) Total Price (in hotel's currency) | (on-screen) ₹ 16,600 $ 172.64 | (on-screen) Chose a basic stay as we spend the entire day outside | (frame) A man and a woman stand looking out over a body of water toward city buildings. An overlay box displays hotel booking information.
  [m_060] (on-screen) Travelled by Metro ₹3,000 | (on-screen) Get 'Nol' card from any metro station | (on-screen) cheapest way to travel | (on-screen) Food ₹6,000 | (on-screen) Carried parathas and ready to eat food | (on-screen) Had only 2 meals outside | (frame) A man and a woman stand together in a modern interior space with arched walls and purple ambient lighting. The man wears a light blue button-down shirt and light-colored trousers with a shoulder bag. The woman wears a black tank top and a sparkling skirt.
  [m_063] (on-screen) Lost chambers acquarium | (on-screen) ₹5,500 | (on-screen) Desert Safari | (on-screen) ₹5,000 | (on-screen) Total entry fees ₹34,000 | (on-screen) Palm Jumeirah | (on-screen) AYA Universe | (on-screen) Compare prices on klook and headout for discounts | (frame) A collage of four photographs showing a couple in different tourist locations with associated costs listed above each scene and a total sum mentioned in the center.
```

**App answer:**

> The total cost of the Dubai trip, adding flights (₹60,000), visa (₹15,000), stay (₹17,000), metro travel (₹3,000), food (₹6,000), and entry fees (₹34,000), is ₹135,000.

Cited: m_056, m_059, m_060, m_063 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2b_04  (qa, list, from qa_dev_04)

**Question:** Which books in my saved reviews got 5 stars?

```text
Gold answer: Our Perfect Storm; Rites of the Starling; The Poison Daughter; Because I K*lled Him
Reference facts (what the saved media says):
  - Book reviews (@gabikozreads). 5 stars: Our Perfect Storm, Rites of the Starling, The Poison Daughter, Because I K*lled Him ('5 stars so far'; 'Because I Killed Him' is accepted).
  - 4.5 stars: Starside, Between Tides & Thunder.
Source text (from the saved media, machine-made, may contain recognition errors):
  [m_036] (on-screen) Our Perfect Storm | (on-screen) Lifelong Friends to Lovers | (on-screen) HE YEARNS | (on-screen) CARLEY FORTUNE #1 New York Times Bestselling Author Our Perfect Storm a novel | (on-screen) 5⭐ 2🌶️ 3🧠 | (on-screen) Standalone Romance | (on-screen) • My FAVORITE Carley Fortune book by far!!! • Lifelong Best Friends to Lovers • FMC, Frankie, is left on her wedding day and 2 months later, her best friend (MMC - George), forces her to get out of the house and go on her honeymoon to Tofino • He wears glasses, is muscley, &has yearned for her for 20+ years!!! • Letter writing, forced proximity, healing | (on-screen) @gabikozreads | (frame) A book review infographic titled 'Our Perfect Storm'. It features the book cover in the center, with a list of tropes and plot points below, and a rating scale using star, chili pepper, and brain icons to the right.
  [m_039] (on-screen) Rites of the Starling | (on-screen) Multiple storylines weaving together | (on-screen) Epic quests to save the continent from infected monsters & to find a cure for the MMC who also has the disease | (on-screen) Book 2 picks up right at the end of Shield of Sparrows but adds another storyline with a new FMC and love story !!! | (on-screen) Personally, I was OBSESSED with all of the characters (and so invested in the new ones)! The lore is unmatched, unwinds like a puzzle & keeps you guessing. BEAUTIFULLY done!! | (on-screen) This will be a trilogy! GIDDY for book 3 in March 2027 !!! | (on-screen) @gabikozreads | (on-screen) DEEP lore & unique magic | (on-screen) Discover the monster within. | (on-screen) RITES OF THE STARLING | (on-screen) #1 NEW YORK TIMES BESTSELLING AUTHOR DEVNEY PERRY | (on-screen) 5 | (on-screen) 2 | (on-screen) 7 | (on-screen) Book 2 in Shield of Sparrows Series (incomplete) | (frame) A book review infographic titled 'Rites of the Starling' featuring the book cover image, star/pepper/brain ratings, bullet points with review details, and the author's social media handle.
  [m_042] (on-screen) The Poison Daughter | (on-screen) SPICY arranged marriage romantasy | (on-screen) • Her magic is a poison kiss. Everyone in the kingdom has magic from a Divine which can read from their aura | (on-screen) • She's an assassin and heiress of the country and he is the rival heir! They're arranged to be married for politics | (on-screen) • Family & political conflicts & vampires! | (on-screen) • Plot twists !!!! Dark!!! Spicy!!! | (on-screen) @gabikozreads | (on-screen) Enemies to Lovers | (on-screen) THE POISON DAUGHTER | (on-screen) SHEILA MASTERSON | (on-screen) 5 | (on-screen) 4 | (on-screen) Standalone Romantasy | (on-screen) • Definitely read this one while you're ovulating LOL | (frame) A book review graphic for 'The Poison Daughter' by Sheila Masterson, including a book cover image, star/pepper/brain ratings, genre descriptions, and bullet-pointed details about the plot.
  [m_044] (on-screen) Because I K*lled Him | (on-screen) THE FIRE GENTLEMEN: BOOK ONE | (on-screen) They have to survive the dangerous academy, facing public execution and d*ath duals with other students | (on-screen) FMC is a low citizen and the daughter of a controversial politician & MMC is a high citizen and is forced to protect her | (on-screen) Some of the most creative and best world-building I’ve ever read | (on-screen) PERFECT SLOW BURN FORBIDDEN ROMANCE | (on-screen) @gabikozreads | (on-screen) BECAUSE I KILLED HIM | (on-screen) EDITH BIRDE | (on-screen) Dystopian Great Gatsby but in the future! | (on-screen) SLOW BURN romance | (on-screen) So far... | (on-screen) Book 1 in a new Dystopian Romance series | (on-screen) Brutal dystopian world where high and low citizens are at war | (on-screen) Everyone is rich and lives in mansions but their real currency is the civil credits they have that are deducted for breaking the rules | (frame) A book review or advertisement graphic featuring a central book cover titled 'Because I Killed Him' by Edith Birde. The image includes descriptive text about the book, a rating section, and a list of bullet points detailing the premise and themes.
  [m_040] (on-screen) Between Tides & Thunder | (on-screen) Arranged Marriage | (on-screen) Reveals from 50% on truly had me SHOOK, I was just along for the ride and didn't expect any of it! | (on-screen) I think everyone will be talking about this one! | (on-screen) @gabikozreads | (on-screen) Rivals to lovers | (on-screen) BETWEEN TIDES & THUNDER LEENA KAZAK | (on-screen) 4.5 | (on-screen) 2 | (on-screen) 5 | (on-screen) Standalone Romantasy | (on-screen) She's a princess & healer, he's the second prince of a rival kingdom & the feared Dark Commander | (on-screen) The perfect standalone romantasy with elemental magic, rivals to lovers romance & the most insane plot twists !!! | (frame) An image featuring a book cover for 'Between Tides & Thunder' by Leena Kazak, surrounded by text describing it as a standalone romantasy novel with specific tropes and ratings.
```

**App answer:**

> Our Perfect Storm by Carley Fortune received 5 stars. Rites of the Starling - Book 2 in Shield of Sparrows Series received 5 stars. Between Tides & Thunder by Leena Kazak received 5 stars. The Poison Daughter by Sheila Masterson received 5 stars.

Cited: m_036, m_039, m_040, m_042 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2b_05  (qa, list, from qa_dev_05)

**Question:** Which places in Dubai did we visit for free?

```text
Gold answer: Wings of Mexico; Dubai Creek; JBR Beach; Old Dubai; Fountain show; Museum view point
Reference facts (what the saved media says):
  - Free (₹0) places: Wings of Mexico, Dubai Creek, JBR Beach, Old Dubai, Fountain show, Museum view point.
  - Paid: Global Village ₹3,000, At the Top Burj Khalifa ₹10,000, Lost Chambers aquarium ₹5,500, Palm Jumeirah ₹5,500, Desert Safari ₹5,000, AYA Universe ₹5,000.
  - Accepted aliases: 'Dubai Fountain' for Fountain show, 'Museum of the Future' for Museum view point.
Source text (from the saved media, machine-made, may contain recognition errors):
  [m_057] (on-screen) Wings of Mexico | (on-screen) ₹0 | (on-screen) Dubai Creek | (on-screen) Global Village | (on-screen) ₹3,000 | (on-screen) بوابة العالم GATE OF THE WORLD | (on-screen) At the top, | (on-screen) Burj Khalifa | (on-screen) ₹10,000 | (frame) A four-panel collage showing various Dubai locations. Top left: a couple posing in front of the Wings of Mexico sculpture with the Burj Khalifa in the background. Top right: a sunset view across Dubai Creek toward the city skyline. Bottom left: the exterior of the Global Village with ornate architecture. Bottom right: an aerial view looking down from the Burj Khalifa.
  [m_062] (on-screen) JBR Beach | (on-screen) ₹0 | (on-screen) Old Dubai | (on-screen) Free places! | (on-screen) Fountain show | (on-screen) Museum view point | (on-screen) EMAAR | (frame) A collage of four images showing a couple at various locations in Dubai, each labeled with the location name and the price symbol for zero rupees. Top left: Couple posing on a beach with a large Ferris wheel in the background, labeled 'JBR Beach'. Top right: Couple standing in an architectural courtyard, labeled 'Old Dubai'. Bottom left: Nighttime view of a fountain show, labeled 'Fountain show'. Bottom right: Couple standing in front of the Museum of the Future, labeled 'Museum view point'. The text 'Free places!' is centered across the middle of the collage.
```

**App answer:**

> JBR Beach is a place in Dubai that can be visited for free. Old Dubai is a place in Dubai that can be visited for free. The Fountain show is a free attraction in Dubai. The Museum view point is a place in Dubai that can be visited for free.

Cited: m_062 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2b_06  (qa, list, from qa_dev_06)

**Question:** Which of my saved recipes say how much protein they have, and how much?

```text
Gold answer: chocolate cashew mousse: 35 g per jar; creamy butter garlic chicken: 55 g
Reference facts (what the saved media says):
  - Each jar has 460 calories, 35 g protein and 12 g fiber.
  - Creamy butter garlic chicken: about 380 calories and 55 g protein.
Source text (from the saved media, machine-made, may contain recognition errors):
  [m_019] (frame) A man holds a small object over an empty plastic blending container in a kitchen setting. | (speech) Did you know if you add cashews? | (on-screen) CASHEWS | (frame) A man is dropping cashews into a plastic blending container. | (speech) Cashews. | (on-screen) Cashews | (frame) A man with glasses and a beige tank top is pouring cashews from a small bowl into a plastic blending container. | (speech) Greek yogurt. | (on-screen) GREEK | (frame) A man holds a spoonful of white substance over a blending container already containing cashews, with a Fage Greek yogurt container visible. | (on-screen) Greek yogurt | (frame) A man with glasses and a beige tank top is scooping Greek yogurt into a blending container that contains cashews. | (speech) Protein powder. | (on-screen) YOGURT | (frame) A man holds a white scoop over a clear blending container on a wooden surface. The container already holds cashews and white creamy substance. The text 'YOGURT' is at the bottom. | (frame) A man holds a white scoop over a clear blending container on a wooden surface. The container holds cashews and white creamy substance. The text 'YOGURT' is at the bottom. | (speech) All I got is chocolate flavor. | (on-screen) All I got is | (frame) A bearded man wearing glasses and a beige tank top holds a scoop of powder over a clear blending container. The container contains a white substance and cashews. The text 'All I got is' appears in the center. | (on-screen) chocolate flavor. | (frame) A bearded man wearing glasses and a beige tank top holds a scoop of powder over a clear blending container. The container contains a white substance and cashews. The text 'chocolate flavor.' appears in the center. | (speech) Milk, vanilla extract and honey. | (on-screen) Milk | (frame) A bearded man wearing glasses and a beige tank top pours milk from a carton into a clear blending container. The container holds cashews and other ingredients. The text 'Milk' appears in the center. | (on-screen) Vanilla extract | (frame) A bearded man wearing glasses and a beige tank top holds a small bottle and pours liquid into a clear blending container. The text 'Vanilla extract' appears in the center. | (on-screen) HARVESTED IN NEW ZEALAND | (on-screen) HILLTOP MANUKA RAW & MONOFLORAL 500+ MGO | (on-screen) AND | (frame) A close-up view shows a spoonful of honey being poured from a jar into a clear blending container containing other ingredients. A portion of the label on the jar is visible. The text 'AND' is at the bottom. | (on-screen) HONEY | (frame) Honey is poured from a spoon into a blender cup containing powder and white cream. | (speech) I'm doing dates instead. | (on-screen) I'm doing | (frame) A man holds a piece of date over a blender cup. | (on-screen) dates instead. | (frame) The man holds a date over the blender cup. | (speech) Pinch of salt. | (on-screen) PINCH | (frame) A person sprinkles a pinch of ingredient into the blender cup. | (speech) Fancy salt. | (on-screen) *himalayan pink salt* | (frame) The man holds a spice grinder over the blender cup. | (speech) Close it, blend it. | (on-screen) Close it. | (frame) A man in a beige tank top is closing a blender jar filled with a thick, light-colored substance. | (on-screen) NINJA | (on-screen) PROFESSIONAL | (on-screen) 900 WATTS | (frame) The man holds the blender jar atop the blender base. | (speech) Then pour this into jars. | (frame) The man holds the blender jar steady on the base. | (on-screen) into jars. | (frame) The man pours a thick, light-colored liquid from the blender jar into one of three glass jars placed on the table. | (frame) The man continues pouring the thick, light-colored liquid into the second glass jar. | (speech) Then add chia seeds. | (on-screen) chia seeds. | (frame) The man uses a small white bowl to add dark seeds, likely chia seeds, to the second glass jar containing the liquid. | (frame) The man is adding chia seeds from a small white bowl into the glass jar. | (speech) Mix it, close it.
  [m_020] (frame) A man looking at his smartphone while a bowl of cooked chicken pieces is being poured into a pan with a creamy, light brown sauce. | (speech) This is the only creamy butter-garlic chicken recipe you need. | (on-screen) only | (frame) A man watching his phone while chicken pieces are being poured into a pan with a creamy, light brown sauce. | (on-screen) garlic | (frame) A man watches his phone while a hand sprinkles chopped green garnish over chicken in a pan. | (on-screen) you | (frame) A man watches his phone while a wooden spatula stirs chicken and green garnish in a pan. | (speech) This comes together very easily in just one pan. | (on-screen) together | (frame) A man watches his phone while a black utensil holds chicken pieces above a white bowl. | (on-screen) easily | (on-screen) pan | (speech) No deep frying, baking or air frying. | (on-screen) deep | (frame) A man watches his phone while a fork presses down on chicken pieces inside a white bowl. | (on-screen) or | (frame) A man in glasses holds a phone, viewing an image of a bowl of food containing meat chunks and green garnish, with a colorful fork poking into a piece of meat. The word 'or' is visible on the image. | (speech) And the most important reason, this is insanely delicious. | (on-screen) most | (frame) The same man views an image of the same bowl of food on his phone, where the word 'most' now appears on the screen. | (on-screen) reason, | (frame) The man views an image of the bowl of food on his phone, now with the word 'reason,' displayed on the screen. | (on-screen) insanely | (frame) The man views a new image on his phone showing hands pulling apart a cooked piece of meat, with the word 'insanely' displayed on the screen. | (on-screen) delicious | (frame) The man continues to view the image of the hands pulling the meat apart on his phone screen, where the word 'delicious' is now shown. | (speech) This looks unbelievable. | (frame) A man in a black tank top and glasses looks directly at the camera, talking. The text 'This looks unbelievable.' is on the screen. | (speech) We are definitely making it. | (on-screen) We are | (frame) The man is shown talking to the camera, with the text 'We are' displayed on the screen. | (on-screen) definitely making it! | (frame) The man in the black tank top continues talking to the camera, holding his phone in one hand near an empty glass container on the table. The text 'definitely making it!' is displayed on the screen. | (speech) Start by mixing together boneless cubes of chicken breast, | (frame) Close-up of a person tearing apart a piece of cooked, breaded, and sauced chicken with their hands. The meat appears tender and white inside. | (on-screen) Start | (frame) Same scene as F0, showing the person holding the torn pieces of cooked chicken. | (frame) A top-down view of raw, cubed chicken pieces in a blue and white patterned bowl. A metal spoon is shown holding a white powder, which is being held over the bowl. | (on-screen) chicken | (frame) The white powder from the spoon in F2 is now being sprinkled onto the raw chicken pieces in the bowl. | (speech) unwashed chicken thighs, | (on-screen) Unwashed | (frame) A man wearing glasses and a black tank top is holding a small plastic container filled with raw chicken cubes above a glass container on the table. | (frame) The man is shown holding an empty plastic container after placing the raw chicken into the glass container on the table. | (speech) with some corn flour, | (on-screen) with some | (frame) The man holds a small brown bowl in one hand while standing behind the glass container of raw chicken. | (speech) a pinch of baking soda, | (on-screen) pinch of baking soda, | (frame) The man is adding a white powder from a small blue packet using a metal spoon into the glass container containing the raw chicken. | (speech) some soy sauce, | (frame) A man pouring soy sauce into a glass dish filled with raw meat and flour. | (speech) salt and pepper. | (on-screen) salt | (frame) A man adding salt from a shaker into the glass dish containing meat and flour. | (speech) Mix it well and set it aside. | (on-screen) Mix it well | (frame) A man using a green silicone spatula to stir the contents of the glass dish. | (on-screen) and set it aside. | (frame) A man moving the glass dish with mixed ingredients to the side. | (speech) Then spray or brush a hot pan with a little bit of oil. | (on-screen) Then | (frame) A hand using a wooden spoon to stir the marinated meat in a blue bowl. | (on-screen) spray | (frame) A hand holding a spoon over the bowl of marinated meat. | (frame) A hand using a spoon to mix or portion the marinated meat in the blue bowl. | (on-screen) with | (frame) A hand using an aerosol spray can to coat the inside of a frying pan. | (on-screen) oil | (on-screen) stahl | (frame) Oil is sprayed into a frying pan with a honeycomb pattern surface, showing the brand name stahl.
```

**App answer:**

> The recipe 'Chocolate Cashew Mousse' contains 35 grams of protein per jar. The recipe 'Creamy Butter Garlic Chicken' contains 55 grams of protein per serving.

Cited: m_019, m_020 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2b_07  (qa, summary, from qa_dev_07)

**Question:** Summarise what I saved about the Andaman Islands.

```text
Must-mention points:
  - places to visit in Port Blair, e.g. Cellular Jail and Ross Island
  - Havelock (Swaraj Dweep) beaches like Radhanagar and activities like scuba diving and snorkeling
  - Neil Island (Shaheed Dweep), e.g. the natural coral bridge
  - where to eat on each island
  - farther places such as Baratang, Diglipur, Little Andaman and Barren Island volcano
Reference facts (what the saved media says):
  - Andaman notes, 10 slides.
  - Port Blair: Cellular Jail, Ross Island (Netaji Subhash Chandra Bose Island) with Japanese bunkers, Corbyn's Cove Beach; day trips to North Bay, Jolly Buoy, Chidiya Tapu.
  - Havelock (Swaraj Dweep), about 57 km from Port Blair by ferry: Radhanagar, Elephant and Kalapathar beaches; scuba diving, snorkeling, sea walking, mangrove kayaking, bioluminescence night kayaking.
  - Neil Island (Shaheed Dweep), about 37 km from Port Blair by ferry: Laxmanpur Beach sunset, natural coral bridge, Sitapur sunrise.
  - Where to eat: Port Blair (New Lighthouse, Annapurna Cafeteria, Amaya rooftop), Havelock (Full Moon Café, Anju Coco Resto, Barefoot Bar), Neil (SeaShell Samovar, Ripon Sea, Blue Sea, Holiday Inn).
  - Farther places: Baratang limestone caves and mud volcanoes, Diglipur, Ross & Smith twin islands, Saddle Peak, Little Andaman (waterfalls), Barren Island active volcano.
  - The notes do not give a best time to visit or any ferry prices.
Source text (from the saved media, machine-made, may contain recognition errors):
  [m_046] (on-screen) Where to Eat in Havelock: | (on-screen) 44. Full Moon Café – Garden café near beach, fresh seafood and continental food | (on-screen) 45. Something Different – A Beachside Café – Funky setup right by the sea | (on-screen) 46. Anju Coco Resto – Known for grilled seafood and great ambience | (on-screen) 47. The Wild Orchid Restaurant – Cozy and candle-lit dinners | (on-screen) 48. Barefoot Bar & Brasserie (Radhanagar) – Upscale, with curated cocktails and fusion cuisine | (on-screen) Neil Island (Shaheed Dweep) | (on-screen) (~37 km from Port Blair by ferry) | (on-screen) Places to Visit on Neil Island | (on-screen) holidify | (frame) A digital note listing five restaurants in Havelock with brief descriptions, followed by a heading for Neil Island (Shaheed Dweep) and a heading for places to visit on Neil Island, featuring a logo for Holidify at the bottom right.
  [m_047] (on-screen) Notes | (on-screen) (Distances from Port Blair vary: 150–325 km) | (on-screen) 67. Karmatang Beach (near Mayabunder, ~240 km) | (on-screen) 68. Diglipur Town | (on-screen) holidify | (on-screen) North & Middle Andaman (Accessible via Diglipur/Mayabunder/Rangat) | (on-screen) 60. Long Island (via Yerrata Jetty, includes mangrove creek ride) | (on-screen) 61. Lalaji Bay Beach (Long Island) | (on-screen) 62. Merk Bay Beach (North Passage Island) | (on-screen) 63. Twin Islands (Ross & Smith) – via Diglipur (~320 km) | (on-screen) 64. Saddle Peak National Park (Diglipur, ~325 km) | (on-screen) 65. Kalipur Beach (Diglipur, ~320 km) | (on-screen) 66. Lamiya Bay Beach (Diglipur, ~325 km) | (frame) A text list titled 'North & Middle Andaman' displaying numbered travel locations and distances in kilometers from Port Blair, with a 'holidify' logo in the bottom right corner.
  [m_048] (on-screen) Notes | (on-screen) Little Andaman | (on-screen) 69. Butler Bay Beach 70. South Bay 71. Whisper Wave Waterfall 72. White Surf Waterfall 73. Netaji Nagar Beach 74. Indira Point (Great Nicobar - southernmost tip of India) 75. Galathea National Park 76. Campbell Bay (remote, requires permits) | (on-screen) Other Islands | (on-screen) 77. Rutland Island - ~20 km south of Port Blair (diving/snorkeling) 78. Rose Island - ~40 km (not to be confused with Ross Island) 79. Katchal Island - Remote Nicobar region (restricted) | (on-screen) holidify | (frame) A list of tourist locations in Little Andaman and other islands, displayed as a notes page.
  [m_049] (on-screen) Notes | (on-screen) 🍴 Where to Eat in Port Blair | (on-screen) holidify | (on-screen) 27. New Lighthouse Restaurant – Seafood with views, iconic spot | (on-screen) 28. Annapurna Cafeteria – Pure veg, local favorite | (on-screen) 29. Amaya (Seashell Hotel) – Rooftop fine dining with sunset views | (on-screen) 30. SeaShell Coral Cove Café – Relaxed setting with coffee and snacks | (on-screen) 31. Bayview at Sinclairs Bayview – Great location for romantic dinner | (on-screen) 🌴 Havelock Island (Swaraj Dweep) | (on-screen) (~57 km from Port Blair by ferry) | (on-screen) 📍 Places to Visit on Havelock | (frame) A note list on a digital screen with a heading 'Where to Eat in Port Blair' followed by a numbered list of five restaurants and their descriptions, and a section heading 'Havelock Island (Swaraj Dweep)' with a sub-label mentioning the distance from Port Blair.
  [m_050] (on-screen) Notes | (on-screen) Where to Eat in Neil Island: | (on-screen) 80. SeaShell Samovar - Elegant café with local and continental food | (on-screen) 81. The Island Café - Beach-facing, relaxed café with smoothies and snacks | (on-screen) 82. Ripon Sea Restaurant - Simple seaside shack with great seafood | (on-screen) 83. Blue Sea Restaurant - Homely meals, good veg options | (on-screen) 84. Holiday Inn Restaurant (Neil) - Local Andaman thalis and affordable eats | (on-screen) holidify | (frame) A screenshot of a notes app page titled 'Where to Eat in Neil Island', listing restaurants with numbered items 80 through 84, followed by descriptions of each, with a Holidify logo in the bottom right corner.
  [m_051] (on-screen) Notes | (on-screen) 49. Bharatpur Beach | (on-screen) 57. Glass-bottom boat rides | (on-screen) 58. Cycling around the island | (on-screen) 59. Stargazing (minimal light pollution) | (on-screen) 🧭 North, Middle & Little Andaman Region | (on-screen) holidify | (on-screen) 50. Laxmanpur Beach 1 – Sunset Point | (on-screen) 51. Laxmanpur Beach 2 – Natural Coral Bridge | (on-screen) 52. Sitapur Beach – Sunrise Point | (on-screen) 53. Ramnagar Beach | (on-screen) 54. Pione Island (30–40 mins boat ride from Neil Island) | (on-screen) 🚗 Day Trips & Activities | (on-screen) 55. Scuba Diving | (on-screen) 56. Snorkeling | (frame) A numbered list in a mobile notes application detailing tourist locations and activities followed by a regional heading.
  [m_052] (on-screen) Notes | (on-screen) 32. Radhanagar Beach | (on-screen) 40. Bioluminescence Tour (night kayaking) | (on-screen) 41. Game Fishing | (on-screen) 42. Elephant Beach Forest Trek | (on-screen) 43. Kalapathar Forest Trail | (on-screen) holidify | (on-screen) 33. Elephant Beach | (on-screen) 34. Kalapathar Beach | (on-screen) 35. Vijaynagar Beach (Beach No. 5) | (on-screen) 🚗 Day Trips & Activities | (on-screen) 36. Scuba Diving (multiple sites) | (on-screen) 37. Snorkeling (Elephant Beach and others) | (on-screen) 38. Sea Walking | (on-screen) 39. Kayaking in mangroves | (frame) A digital note listing numbered items related to beaches, trips, and activities, concluding with a Holidify brand logo in the bottom right corner.
  [m_053] (on-screen) Notes | (on-screen) 10. Wandoor Beach | (on-screen) 18. Baratang Island – Limestone Caves & Mud Volcanoes (100–105 km) | (on-screen) holidify | (on-screen) 11. North Bay Island (via boat from Aberdeen Jetty) | (on-screen) 12. Guitar Island Beach (~1.5 hrs by boat from Port Blair) | (on-screen) 🚗 Day Trips Around Port Blair | (on-screen) 13. Jolly Buoy Island (via ferry from Wandoor) | (on-screen) 14. Red Skin Island (seasonal alternative to Jolly Buoy) | (on-screen) 15. Mount Harriet National Park (15 km) | (on-screen) 16. Chidiya Tapu (28 km) | (on-screen) 17. Rubber Plantations, Manglutan (14 km) | (frame) A screenshot of a mobile note application displaying a list of tourist locations numbered 10 to 18 under a heading "Day Trips Around Port Blair" with a car emoji.
  [m_054] (on-screen) Notes | (on-screen) Things to do in Andaman and Nicobar Islands | (on-screen) 7. Science Centre | (on-screen) 8. Sri Vetrimalai Murugan Temple | (on-screen) 9. Corbyn's Cove Beach | (on-screen) holidify | (on-screen) Port Blair | (on-screen) Places to Visit in the City | (on-screen) 1. Cellular Jail | (on-screen) 2. Ross Island (Netaji Subhash Chandra Bose Island) including Japanese Bunkers | (on-screen) 3. Samudrika Naval Marine Museum | (on-screen) 4. Anthropological Museum | (on-screen) 5. Forest Museum | (on-screen) 6. Chatham Saw Mill | (frame) A screenshot of a 'Notes' application page containing a list of places to visit in Port Blair, Andaman and Nicobar Islands. The text lists nine locations, including Cellular Jail and various museums, and includes a 'holidify' logo at the bottom right.
  [m_055] (on-screen) Notes | (on-screen) 19. Mangrove Creeks via Baratang (100 km) | (on-screen) 20. Barren Island (active volcano, 135 km by sea) | (on-screen) 21. Narcondam Island (volcanic island, restricted access, 256 km NE) | (on-screen) 22. Avis Island (near Mayabunder, ~100 km) | (on-screen) 23. Stewart Island (near Mayabunder, ~300 km) | (on-screen) 24. Raman Bageecha Beach (Rangat, ~170 km) | (on-screen) 25. Panchavati Waterfall (Rangat, ~170 km) | (on-screen) 26. Pathi Level Beach (Diglipur area, ~300 km) | (on-screen) holidify | (frame) A digital note listing tourist attractions numbered from 19 to 26, each with a location and distance description. The bottom right corner displays a 'holidify' logo.
```

**App answer:**

> The Andaman Islands include several notable tourist locations such as Bharatpur Beach, Laxmanpur Beach 1 (Sunset Point), Butler Bay Beach, South Bay, Whisper Wave Waterfall, White Surf Waterfall, and Netaji Nagar Beach. Other significant sites include Indira Point on Great Nicobar, Galathea National Park, and Campbell Bay which is remote and requires permits. Nearby islands of interest are Rutland Island, about 20 km south of Port Blair known for diving and snorkeling, Rose Island about 40 km away, and Katchal Island in the remote Nicobar region which is restricted.

Cited: m_051, m_048 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2b_08  (qa, short_text, from qa_dev_08)

**Question:** What oven temperature does my butter garlic chicken recipe use?

```text
Expected behaviour: say it is NOT in the saved media (not-found question).
Reference facts (what the saved media says):
  - Creamy butter garlic chicken: about 380 calories and 55 g protein.
  - Chicken thigh coated in cornflour, a pinch of baking soda, soy sauce and pepper.
  - Cooked in a pan on medium heat, 2 to 3 minutes per side, about 15 minutes in total. No oven is used.
  - Sauce: butter, chopped garlic, soy sauce and a puree of high-protein paneer; finished with honey, spring onion and lime juice.
```

**App answer:**

> The provided passages for the butter garlic chicken recipe do not specify any oven temperature, and the recipe explicitly mentions no baking or oven use, only pan cooking on medium heat.

Cited: none (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2b_09  (qa, short_text, from qa_dev_09)

**Question:** How much did the hotel cost on my Vietnam trip?

```text
Expected behaviour: say it is NOT in the saved media (not-found question).
Reference facts (what the saved media says):
  - Vietnam reel (m_015): Hanoi (Hoan Kiem Lake, Ngoc Son Temple, cafe hopping, cycling), Ninh Binh/Trang An (boat ride through caves), Ha Long Bay cruise with kayaking and a pearl farm, train south to Da Nang, Marble Mountains, Hoi An (basket boat), Ba Na Hills (cable car).
  - Transport: flight, train and boat. The reel gives no costs at all (no hotel price).
  - A different saved item (Dubai trip) gives a stay cost of ₹17,000.
```

**App answer:**

> The provided passages do not contain any information about the cost of the hotel on your Vietnam trip.

Cited: none (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2b_10  (qa, short_text, from qa_dev_10)

**Question:** Do I have anything saved about a trip to Meghalaya?

```text
Expected behaviour: say it is NOT in the saved media (not-found question).
Reference facts (what the saved media says):
  - Northeast India reel (m_012): opens with 'Northeast isn't just about Meghalaya', then covers Tawang in Arunachal Pradesh (snow peaks, Sangti Valley, Jung Waterfalls, Bum La Pass) and Kaziranga National Park in Assam (one-horned rhinoceros, jungle safari).
  - No saved item is about a trip to Meghalaya.
```

**App answer:**

> No saved information about a trip to Meghalaya found in the provided passages.

Cited: none (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2b_11  (extraction_summary, summary, from ext_dev_01)

**Question:** Summarise this saved food item (m_019).

```text
Must-mention points:
  - high-protein chocolate cashew mousse blended, no cooking
  - set in jars in the fridge for about two hours
  - each jar has 460 calories, 35 g protein and 12 g fiber
Reference facts (what the saved media says):
  - high-protein chocolate cashew mousse blended, no cooking
  - set in jars in the fridge for about two hours
  - each jar has 460 calories, 35 g protein and 12 g fiber
  - dish_name: chocolate cashew mousse
  - ingredients_list: cashew; greek yogurt; chocolate whey protein; milk; vanilla extract; honey; himalayan pink salt; chia seeds; strawberry; dark chocolate
  - preparation_list: add cashews, greek yogurt, chocolate whey, milk, vanilla extract, honey and pink salt to a blender; blend it; pour into jars; add chia seeds and mix; close the jars and keep in the fridge for about two hours; top with fruit or dark chocolate
  - equipment_list: blender; jar
Source text (from the saved media, machine-made, may contain recognition errors):
  [m_019] (frame) A man holds a small object over an empty plastic blending container in a kitchen setting. | (speech) Did you know if you add cashews? | (on-screen) CASHEWS | (frame) A man is dropping cashews into a plastic blending container. | (speech) Cashews. | (on-screen) Cashews | (frame) A man with glasses and a beige tank top is pouring cashews from a small bowl into a plastic blending container. | (speech) Greek yogurt. | (on-screen) GREEK | (frame) A man holds a spoonful of white substance over a blending container already containing cashews, with a Fage Greek yogurt container visible. | (on-screen) Greek yogurt | (frame) A man with glasses and a beige tank top is scooping Greek yogurt into a blending container that contains cashews. | (speech) Protein powder. | (on-screen) YOGURT | (frame) A man holds a white scoop over a clear blending container on a wooden surface. The container already holds cashews and white creamy substance. The text 'YOGURT' is at the bottom. | (frame) A man holds a white scoop over a clear blending container on a wooden surface. The container holds cashews and white creamy substance. The text 'YOGURT' is at the bottom. | (speech) All I got is chocolate flavor. | (on-screen) All I got is | (frame) A bearded man wearing glasses and a beige tank top holds a scoop of powder over a clear blending container. The container contains a white substance and cashews. The text 'All I got is' appears in the center. | (on-screen) chocolate flavor. | (frame) A bearded man wearing glasses and a beige tank top holds a scoop of powder over a clear blending container. The container contains a white substance and cashews. The text 'chocolate flavor.' appears in the center. | (speech) Milk, vanilla extract and honey. | (on-screen) Milk | (frame) A bearded man wearing glasses and a beige tank top pours milk from a carton into a clear blending container. The container holds cashews and other ingredients. The text 'Milk' appears in the center. | (on-screen) Vanilla extract | (frame) A bearded man wearing glasses and a beige tank top holds a small bottle and pours liquid into a clear blending container. The text 'Vanilla extract' appears in the center. | (on-screen) HARVESTED IN NEW ZEALAND | (on-screen) HILLTOP MANUKA RAW & MONOFLORAL 500+ MGO | (on-screen) AND | (frame) A close-up view shows a spoonful of honey being poured from a jar into a clear blending container containing other ingredients. A portion of the label on the jar is visible. The text 'AND' is at the bottom. | (on-screen) HONEY | (frame) Honey is poured from a spoon into a blender cup containing powder and white cream. | (speech) I'm doing dates instead. | (on-screen) I'm doing | (frame) A man holds a piece of date over a blender cup. | (on-screen) dates instead. | (frame) The man holds a date over the blender cup. | (speech) Pinch of salt. | (on-screen) PINCH | (frame) A person sprinkles a pinch of ingredient into the blender cup. | (speech) Fancy salt. | (on-screen) *himalayan pink salt* | (frame) The man holds a spice grinder over the blender cup. | (speech) Close it, blend it. | (on-screen) Close it. | (frame) A man in a beige tank top is closing a blender jar filled with a thick, light-colored substance. | (on-screen) NINJA | (on-screen) PROFESSIONAL | (on-screen) 900 WATTS | (frame) The man holds the blender jar atop the blender base. | (speech) Then pour this into jars. | (frame) The man holds the blender jar steady on the base. | (on-screen) into jars. | (frame) The man pours a thick, light-colored liquid from the blender jar into one of three glass jars placed on the table. | (frame) The man continues pouring the thick, light-colored liquid into the second glass jar. | (speech) Then add chia seeds. | (on-screen) chia seeds. | (frame) The man uses a small white bowl to add dark seeds, likely chia seeds, to the second glass jar containing the liquid. | (frame) The man is adding chia seeds from a small white bowl into the glass jar. | (speech) Mix it, close it.
```

**App answer:**

> This recipe demonstrates how to make a chocolate cashew mousse using cashews, Greek yogurt, chocolate-flavored protein powder, milk, vanilla extract, honey (or dates as an alternative), and a pinch of Himalayan pink salt. The mixture is blended, poured into jars, optionally mixed with chia seeds, refrigerated for at least two hours to thicken, and can be served with fruit toppings as a nutritious breakfast or snack rich in protein and fiber.

Cited: m_019 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2b_12  (extraction_summary, summary, from ext_dev_02)

**Question:** Summarise this saved food item (m_020).

```text
Must-mention points:
  - pan-fried chicken in a creamy sauce made from a high-protein paneer puree
  - about 380 calories and 55 g protein
  - chicken is coated in cornflour, baking soda, soy sauce and pepper before cooking
Reference facts (what the saved media says):
  - pan-fried chicken in a creamy sauce made from a high-protein paneer puree
  - about 380 calories and 55 g protein
  - chicken is coated in cornflour, baking soda, soy sauce and pepper before cooking
  - dish_name: creamy butter garlic chicken
  - ingredients_list: chicken thigh; cornflour; baking soda; soy sauce; pepper; oil; butter; garlic; high-protein paneer; honey; spring onion; lime juice
  - preparation_list: mix the chicken with cornflour, a pinch of baking soda, soy sauce and pepper; brush the pan with a little oil and heat on medium; cook the chicken 2 to 3 minutes on each side, about 15 minutes in total, then take it out; add 2 tablespoons of butter and lots of chopped garlic to the pan; add soy sauce, reduce the flame and stir in a smooth puree of high-protein paneer; season and add a drizzle of honey; add the fried chicken back and mix; finish with spring onions and lime juice
  - equipment_list: pan; brush; blender
  - cooking_time: 15 minutes
Source text (from the saved media, machine-made, may contain recognition errors):
  [m_020] (frame) A man looking at his smartphone while a bowl of cooked chicken pieces is being poured into a pan with a creamy, light brown sauce. | (speech) This is the only creamy butter-garlic chicken recipe you need. | (on-screen) only | (frame) A man watching his phone while chicken pieces are being poured into a pan with a creamy, light brown sauce. | (on-screen) garlic | (frame) A man watches his phone while a hand sprinkles chopped green garnish over chicken in a pan. | (on-screen) you | (frame) A man watches his phone while a wooden spatula stirs chicken and green garnish in a pan. | (speech) This comes together very easily in just one pan. | (on-screen) together | (frame) A man watches his phone while a black utensil holds chicken pieces above a white bowl. | (on-screen) easily | (on-screen) pan | (speech) No deep frying, baking or air frying. | (on-screen) deep | (frame) A man watches his phone while a fork presses down on chicken pieces inside a white bowl. | (on-screen) or | (frame) A man in glasses holds a phone, viewing an image of a bowl of food containing meat chunks and green garnish, with a colorful fork poking into a piece of meat. The word 'or' is visible on the image. | (speech) And the most important reason, this is insanely delicious. | (on-screen) most | (frame) The same man views an image of the same bowl of food on his phone, where the word 'most' now appears on the screen. | (on-screen) reason, | (frame) The man views an image of the bowl of food on his phone, now with the word 'reason,' displayed on the screen. | (on-screen) insanely | (frame) The man views a new image on his phone showing hands pulling apart a cooked piece of meat, with the word 'insanely' displayed on the screen. | (on-screen) delicious | (frame) The man continues to view the image of the hands pulling the meat apart on his phone screen, where the word 'delicious' is now shown. | (speech) This looks unbelievable. | (frame) A man in a black tank top and glasses looks directly at the camera, talking. The text 'This looks unbelievable.' is on the screen. | (speech) We are definitely making it. | (on-screen) We are | (frame) The man is shown talking to the camera, with the text 'We are' displayed on the screen. | (on-screen) definitely making it! | (frame) The man in the black tank top continues talking to the camera, holding his phone in one hand near an empty glass container on the table. The text 'definitely making it!' is displayed on the screen. | (speech) Start by mixing together boneless cubes of chicken breast, | (frame) Close-up of a person tearing apart a piece of cooked, breaded, and sauced chicken with their hands. The meat appears tender and white inside. | (on-screen) Start | (frame) Same scene as F0, showing the person holding the torn pieces of cooked chicken. | (frame) A top-down view of raw, cubed chicken pieces in a blue and white patterned bowl. A metal spoon is shown holding a white powder, which is being held over the bowl. | (on-screen) chicken | (frame) The white powder from the spoon in F2 is now being sprinkled onto the raw chicken pieces in the bowl. | (speech) unwashed chicken thighs, | (on-screen) Unwashed | (frame) A man wearing glasses and a black tank top is holding a small plastic container filled with raw chicken cubes above a glass container on the table. | (frame) The man is shown holding an empty plastic container after placing the raw chicken into the glass container on the table. | (speech) with some corn flour, | (on-screen) with some | (frame) The man holds a small brown bowl in one hand while standing behind the glass container of raw chicken. | (speech) a pinch of baking soda, | (on-screen) pinch of baking soda, | (frame) The man is adding a white powder from a small blue packet using a metal spoon into the glass container containing the raw chicken. | (speech) some soy sauce, | (frame) A man pouring soy sauce into a glass dish filled with raw meat and flour. | (speech) salt and pepper. | (on-screen) salt | (frame) A man adding salt from a shaker into the glass dish containing meat and flour. | (speech) Mix it well and set it aside. | (on-screen) Mix it well | (frame) A man using a green silicone spatula to stir the contents of the glass dish. | (on-screen) and set it aside. | (frame) A man moving the glass dish with mixed ingredients to the side. | (speech) Then spray or brush a hot pan with a little bit of oil. | (on-screen) Then | (frame) A hand using a wooden spoon to stir the marinated meat in a blue bowl. | (on-screen) spray | (frame) A hand holding a spoon over the bowl of marinated meat. | (frame) A hand using a spoon to mix or portion the marinated meat in the blue bowl. | (on-screen) with | (frame) A hand using an aerosol spray can to coat the inside of a frying pan. | (on-screen) oil | (on-screen) stahl | (frame) Oil is sprayed into a frying pan with a honeycomb pattern surface, showing the brand name stahl.
```

**App answer:**

> This recipe demonstrates how to make creamy butter garlic chicken using boneless chicken pieces marinated with corn flour, baking soda, soy sauce, salt, and pepper, cooked in ghee, and then combined with a sauce made from butter, chopped garlic, soy sauce, chili flakes, pepper, and a puree of low-fat high-protein paneer blended with hot water, seasoned with salt and honey, and garnished with chopped spring onions and lime juice. The dish is described as creamy, tangy, juicy, crispy, buttery, and garlicky, with about 380 calories and 55 grams of protein per serving.

Cited: m_020 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2b_13  (extraction_summary, summary, from ext_dev_03)

**Question:** Summarise this saved fitness item (m_022).

```text
Must-mention points:
  - build a lower body workout from movement patterns: squat, hinge, lunge, isolation, balance and plyometrics
  - include at least one exercise from each pattern
  - plyometrics such as squat jumps train joints to absorb impact
Reference facts (what the saved media says):
  - build a lower body workout from movement patterns: squat, hinge, lunge, isolation, balance and plyometrics
  - include at least one exercise from each pattern
  - plyometrics such as squat jumps train joints to absorb impact
  - workout_name: lower body workout
  - exercises_list: leg press; hack squat; super squats; axe squats; belt squat; deadlift; romanian deadlift; hip thrust; step up; lunge; bulgarian split squat; single leg squat; leg extension; leg curl; hip abduction; hip adduction; single leg deadlift; squat jump; box jump; jumping lunge
  - equipment_list: barbell; dumbbell; Machines (leg press, hack squat, belt squat)
Source text (from the saved media, machine-made, may contain recognition errors):
  [m_022] (on-screen) Warm up Squat Hinge Lunge Isolation Balance Plyometrics Dbl / Bb / Smith Leg press Hack Squat, Su Belt Dead lifts Romanian D.L Hip thrusters Step ups Lunges Bulgarian split squats Single Leg Squats Leg extensions Leg curls Hip Abduction / Addu S.L D.L Squats on an unev Squat jumps Jumping Lunges | (frame) A list of warm-up exercises is written on white paper, categorized by movement pattern including squat, hinge, lunge, isolation, balance, and plyometrics. | (speech) Today, let's discuss a simple way to build your own lower body workout. | (on-screen) discuss | (frame) The handwritten list of warm-up exercises is visible with the word 'discuss' overlaid in the center. | (on-screen) a simple way to build your own | (frame) The handwritten list of warm-up exercises is visible with the text 'a simple way to build your own' overlaid in the center. | (on-screen) body | (frame) The handwritten list of warm-up exercises is visible with the word 'body' overlaid in the center. | (speech) With the lower body workout, we want to ensure that we include three movement patterns, that | (on-screen) With the lower | (frame) The handwritten list of warm-up exercises is visible with the text 'With the lower' overlaid in the center. | (on-screen) we want to ensure | (frame) The handwritten list of warm-up exercises is visible with the text 'we want to ensure' overlaid in the center. | (on-screen) we want to ensure that we include | (frame) The handwritten list of warm-up exercises is visible with the text 'we want to ensure that we include' overlaid in the center. | (on-screen) movement | (frame) A person holds a pen near the handwritten list of warm-up exercises, with the word 'movement' overlaid in the center. | (speech) is the squat, the hinge and the lunge. | (on-screen) Warm up | (on-screen) Squat | (on-screen) Hinge | (on-screen) Lunge | (on-screen) Isolation | (on-screen) Balance | (on-screen) Plyometrics | (on-screen) That is the | (frame) A person's hand with a pen pointing to 'Squat' on a handwritten list titled 'Warm up'. | (on-screen) Dead lifts | (frame) A person's hand with a pen pointing to 'Hinge' on a handwritten list. | (on-screen) Romanian D.L | (on-screen) Hip thrusters | (on-screen) Step ups | (frame) A person's hand with a pen pointing to 'Lunge' on a handwritten list. | (on-screen) lunge | (on-screen) Bulgarian split squats | (frame) A person's hand with a pen pointing to 'Squat' on the handwritten list. | (speech) With the squat pattern, you have movements like the tumble, barbell and with machine | (on-screen) With the | (on-screen) Dbl/Bb/Smith Machine | (on-screen) Leg press | (on-screen) Hack Squat, Super Squat, Belt Squat | (on-screen) pattern you have | (frame) A person's hand with a pen pointing to the top section of the handwritten list.
```

**App answer:**

> This source explains a simple method to create an effective lower body workout by including three essential movement patterns: squat, hinge, and lunge. It details various exercises under each pattern, such as barbell squats, deadlifts, Romanian deadlifts, step-ups, lunges, and Bulgarian split squats, and emphasizes adding isolation movements like leg extensions and curls for targeted muscles. The importance of balance training, plyometrics, and training on uneven surfaces is highlighted for long-term health and injury prevention, especially as one ages.

Cited: m_022 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2b_14  (extraction_summary, summary, from ext_dev_04)

**Question:** Summarise this saved fitness item (m_028).

```text
Must-mention points:
  - a 5-day split: glutes & quads, back & biceps, abs/core/cardio, hamstrings & glutes, shoulders/chest/triceps
  - most lifts are 4 sets of 10
  - abs are 20 seconds each and cardio is stair master 25 min and incline treadmill walk 30 min
Reference facts (what the saved media says):
  - Daily exercises slide: a 5-day split: glutes & quads; back & biceps; abs/core/cardio; hamstrings & glutes; shoulders/chest/triceps.
  - Most lifts are 4 sets of 10 (e.g. hip thrusts, lat pulldowns, RDL).
  - Abs 20 seconds each, plank 1 min; cardio: stair master 25 min, incline treadmill walk 30 min.
Source text (from the saved media, machine-made, may contain recognition errors):
  [m_028] (on-screen) DAILY EXERCISES | (on-screen) MONDAY: glutes & quads | (on-screen) FRIDAY: shoulders, chest, triceps | (on-screen) DB bench press 4x10 DB lateral raises 4x10 rear delt pull 4x10 tricep pull downs 4x10 DB overhead press 4x10 pull ups (as many as you can :) | (on-screen) CONSISTENCY IS KEY | (on-screen) hip thrusts 4x10 bulgarian squats 4x10 glute kickbacks 4x10 hamstring curls 4x10 leg extension 4x10 lunges 4x10 | (on-screen) TUESDAY: back & biceps | (on-screen) lat pulldowns 4x10 single arm cable rows 4x10 bicep curls 4x10 bench press 4x10 DB overhead press 4x10 | (on-screen) WEDNESDAY: abs, core, cardio | (on-screen) ABS (20 sec each exercise) hollow hold flutter kicks tuck ups plank (1 min) | (on-screen) CARDIO stair master (25 minutes) incline walk on treadmill (30 minutes) | (on-screen) THURSDAY: hamstring & glutes | (on-screen) RDL 4x10 single leg hip thrusts 4x10 glute kickbacks 4x10 back extension 4x10 hamstring curls 4x10 bulgarians 4x10 | (frame) An infographic titled 'DAILY EXERCISES' listing workout routines for Monday through Friday, with icons representing specific muscle groups and exercises.
```

**App answer:**

> This daily fitness workout routine outlines specific exercises targeting different muscle groups each weekday: Monday focuses on glutes and quads; Tuesday on back and biceps; Wednesday on abs, core, and cardio; Thursday on hamstrings and glutes; and Friday on shoulders, chest, and triceps. Each exercise typically involves 4 sets of 10 repetitions, with cardio sessions including stair master and treadmill incline walking.

Cited: m_028 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2b_15  (extraction_summary, summary, from ext_dev_05)

**Question:** Summarise this saved travel item (m_015).

```text
Must-mention points:
  - a trip across Vietnam from Hanoi and Ninh Binh to Ha Long Bay, Da Nang, Hoi An and Ba Na Hills
  - includes a Ha Long Bay cruise with kayaking and a pearl farm
  - travels south by train to Da Nang
Reference facts (what the saved media says):
  - Vietnam reel (m_015): Hanoi (Hoan Kiem Lake, Ngoc Son Temple, cafe hopping, cycling), Ninh Binh/Trang An (boat ride through caves), Ha Long Bay cruise with kayaking and a pearl farm, train south to Da Nang, Marble Mountains, Hoi An (basket boat), Ba Na Hills (cable car).
  - Transport: flight, train and boat. The reel gives no costs at all (no hotel price).
Source text (from the saved media, machine-made, may contain recognition errors):
  [m_015] (on-screen) VIETNAM ITINERARY | (frame) A person is cycling along a rural road next to a field, with limestone mountains in the background. | (speech) So many of you asked for Vietnam itinerary. | (on-screen) so many of you asked for Vietnam | (frame) A person is cycling along a rural road, with text overlaid on the screen. | (speech) Now, if your manager is giving only 9 days leave, | (on-screen) now if your manager is giving only | (on-screen) SPRINT | (on-screen) HUNG NHAT | (frame) A close-up shot of a person cycling, with text overlaid on the screen. | (frame) A person is standing by a wooden railing overlooking a river with boats. | (on-screen) 1394 | (on-screen) nine days leave | (frame) Multiple boats with people are traveling through a narrow passage between limestone cliffs covered in greenery. | (speech) this is going to be your itinerary. | (on-screen) this is going to be your itinerary | (frame) A person stands in a temple hall in front of a large golden Buddha statue. | (frame) The person standing in the temple hall looks up. | (on-screen) so just save it day 1 arrive at | (frame) A view of the sea with mountains and two cruise ships in the mist. | (speech) So just save it. | (frame) An aerial night view of a city illuminated by lights, seen through the window of an airplane with the wing visible on the right. | (speech) Day 1. | (speech) Arrive at Hanoi. | (on-screen) Hanoi | (frame) Interior view of an airplane cabin where passengers are seated; a man and a woman in the foreground look towards each other while seated. | (speech) Check in at your hotel. | (on-screen) check in at your hotel start | (frame) A hotel bedroom featuring a bed with white linens against a wall with a large, painted botanical mural. | (speech) Start exploring the city. | (on-screen) CHẤT LƯỢNG CAO HOÀNG ANH 987 151 811 962 980 868 | (on-screen) exploring the city | (frame) A narrow city street lined with buildings and parked motorcycles, decorated with many small red flags hanging overhead. | (speech) Try Banh Mi. | (on-screen) VIETNAM ITINERARY 🇻🇳 | (on-screen) try banh mi do | (on-screen) cafe hopping | (frame) A person is holding a Banh Mi wrapped in brown paper, with a small circular inset video in the top right showing a person's face. | (speech) Do cafe hopping. | (frame) A person is holding a Banh Mi wrapped in brown paper, with a small circular inset video in the top right showing a person's face. This frame is visually identical to F0. | (on-screen) TVT DIAMOND | (on-screen) NHA KHOA | (frame) A selfie view of a man and a woman walking down a street with a store named TVT Diamond in the background. | (speech) Ride the cyclo in aesthetic lanes.
```

**App answer:**

> This 9-day Vietnam itinerary starts in Hanoi with city exploration including Banh Mi tasting, cyclo rides, and visits to cultural sites like the Temple of Literature. It continues to Ninh Binh for cycling tours and cave trekking, then to Halong Bay for a pearl museum visit and overnight cruise with kayaking. Next is Da Nang with beach relaxation, spa sessions, and the Dragon Show, followed by Bana Hills featuring a European-style village and the Golden Bridge. The trip proceeds to Ho Chi Minh City to explore Cu Chi Tunnels and a shooting range, then to the Mekong Delta for boat rides and village life experiences, ending with shopping at Ben Thanh Market or Saigon Square before returning home.

Cited: m_015 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2b_16  (extraction_summary, summary, from ext_dev_06)

**Question:** Summarise this saved travel item (m_063).

```text
Must-mention points:
  - 4 paid attractions in Dubai with prices: Lost Chambers aquarium ₹5,500, Desert Safari ₹5,000, Palm Jumeirah ₹5,500, AYA Universe ₹5,000
  - total entry fees for the trip were ₹34,000
  - tip: compare prices on Klook and Headout for discounts
Reference facts (what the saved media says):
  - Dubai paid attractions slide: Lost Chambers aquarium ₹5,500, Desert Safari ₹5,000, Palm Jumeirah ₹5,500, AYA Universe ₹5,000.
  - Total entry fees ₹34,000.
  - Tip: compare prices on Klook and Headout for discounts.
Source text (from the saved media, machine-made, may contain recognition errors):
  [m_063] (on-screen) Lost chambers acquarium | (on-screen) ₹5,500 | (on-screen) Desert Safari | (on-screen) ₹5,000 | (on-screen) Total entry fees ₹34,000 | (on-screen) Palm Jumeirah | (on-screen) AYA Universe | (on-screen) Compare prices on klook and headout for discounts | (frame) A collage of four photographs showing a couple in different tourist locations with associated costs listed above each scene and a total sum mentioned in the center.
```

**App answer:**

> This source lists various tourist attractions in Dubai including Lost Chambers Aquarium, Desert Safari, Palm Jumeirah, and AYA Universe, along with their entry fees totaling ₹34,000. It also suggests comparing prices on Klook and Headout for discounts.

Cited: m_063 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2b_17  (extraction_summary, summary, from ext_dev_07)

**Question:** Summarise this saved learning item (m_006).

```text
Must-mention points:
  - a 30-day reading list for foundational philosophy, week by week
  - starts with ancient philosophy (Plato's Meno and Euthyphro, Marcus Aurelius' Meditations), then early modern (Descartes, Hume), then ethics (Mill, Kant, Singer)
  - read texts as arguments, not conclusions; use the Stanford Encyclopedia of Philosophy for unclear terms; most books are free on Project Gutenberg
Reference facts (what the saved media says):
  - a 30-day reading list for foundational philosophy, week by week
  - starts with ancient philosophy (Plato's Meno and Euthyphro, Marcus Aurelius' Meditations), then early modern (Descartes, Hume), then ethics (Mill, Kant, Singer)
  - read texts as arguments, not conclusions; use the Stanford Encyclopedia of Philosophy for unclear terms; most books are free on Project Gutenberg
  - topic: foundational philosophy reading list
  - concepts_list: ancient philosophy; early modern philosophy; ethics; what knowledge is; is something good because the gods command it; problem of induction; utilitarianism; intentions versus consequences; reading arguments critically
  - definitions_list: ancient philosophy: foundational systems of thought in Greece, India and China from about the 6th century BCE to the fall of the Roman Empire; early modern philosophy (16th-18th centuries): a shift from medieval scholasticism toward reason, science and individualism; ethics: the branch of philosophy that studies right and wrong, good and bad, and moral duty
  - resources_list: Plato, Meno; Plato, Euthyphro; Marcus Aurelius, Meditations; Descartes, Meditations on First Philosophy; Hume, An Enquiry Concerning Human Understanding; Mill, Utilitarianism; Kant, Groundwork of the Metaphysics of Morals; Peter Singer, Famine, Affluence and Morality; Philosophize This! podcast; Stanford Encyclopedia of Philosophy; Project Gutenberg
Source text (from the saved media, machine-made, may contain recognition errors):
  [m_006] (on-screen) learn to think in 30 days | (on-screen) If I only had 30 days to | (frame) A woman sits at a wooden table, looking towards the camera. She wears a cream-colored knit cardigan and a small cross necklace. | (speech) If I only had 30 days to learn foundational philosophy, then this is exactly what I would be doing. | (frame) The woman is holding a closed dark-red notebook in her hands. | (on-screen) philosophy, then this | (frame) The woman begins to open the dark-red notebook. | (on-screen) is exactly what I would | (frame) The woman holds the notebook open while looking at it. | (frame) The woman holds the open notebook, looking towards the camera while speaking. | (speech) Note that before I give you the reading list, it's really important that you understand the method with which you should be engaging with this content. | (on-screen) Note that before I give | (frame) The woman holds the notebook up in one hand. | (frame) The woman continues to hold the notebook up in one hand while speaking. | (on-screen) really important that | (frame) The woman holds the notebook in front of her chest. | (on-screen) you understand the | (frame) A woman is talking to the camera, wearing a white cardigan and a small necklace, sitting at a wooden desk with a board behind her. | (on-screen) should be engaging | (frame) A woman is talking to the camera, gesturing with her hands. | (on-screen) with this content | (frame) A woman is talking to the camera, looking at the lens. | (speech) Every philosophical text is making an argument. It is not giving you conclusions. | (on-screen) Every philosophical | (frame) A woman is talking to the camera, making hand gestures. | (on-screen) text is making an | (frame) A woman is talking to the camera. | (on-screen) argument, it is not | (frame) A woman is talking to the camera, clasping her hands together. | (on-screen) giving you conclusions | (speech) This means you need to be reading them critically. | (on-screen) This means you need | (frame) A woman is talking to the camera, holding her hands together in front of her. | (on-screen) critically | (frame) A woman wearing a white cardigan is speaking and gesturing with her hands. The word 'critically' appears as overlay text. | (speech) Week one, we're going to start in ancient philosophy. | (on-screen) Week 1, we are going | (frame) The woman is talking and pointing upwards with her right index finger. Overlay text reads 'Week 1, we are going'. | (on-screen) philosophy | (on-screen) Ancient philosophy refers to the foundational systems of thought developed in early civilizations—most notably in Greece, India, and China—roughly between the 6th century BCE and the fall of the Roman Empire. Unlike modern, purely academic philosophy, it was primarily a holistic, practical way of life aimed at achieving wisdom and virtuous living. bmcr.brynmawr.edu +1 | (frame) The woman is talking. An overlay displays the word 'philosophy' above a block of text explaining ancient philosophy. | (speech) That's not because it's long, but because these older philosophical texts are posing the questions that later texts go on to answer. | (on-screen) long, but because | (frame) The woman continues to speak. Overlay text reads 'long, but because' above the same text block about ancient philosophy. | (on-screen) these older | (frame) The woman talks and moves her hands. Overlay text reads 'these older' above the same text block about ancient philosophy. | (on-screen) philosophical texts are | (frame) The woman is speaking, looking towards the camera. Overlay text reads 'philosophical texts are' above the same text block about ancient philosophy. | (on-screen) posing the questions | (frame) The woman gestures with her hands while speaking. Overlay text reads 'posing the questions' above the same text block about ancient philosophy. | (frame) The woman is speaking. Overlay text reads 'posing the questions' above the same text block about ancient philosophy. | (on-screen) that later texts go on | (frame) A woman is talking in front of a camera with an information box about ancient philosophy superimposed on the screen. The box contains text and a URL. | (on-screen) answer | (frame) A woman speaking to the camera with a caption 'answer' above an information box about ancient philosophy. | (speech) Start with Plato's menu. It will take you about two hours. | (on-screen) Start with Plato's | (frame) A woman speaking to the camera with the caption 'Start with Plato's' superimposed in the center. | (on-screen) It will take you | (on-screen) MENO PLATO | (frame) A woman speaking to the camera with the caption 'It will take you' and a book cover image for 'MENO PLATO' on the left side. | (on-screen) about two hours | (frame) A woman speaking to the camera with the caption 'about two hours' and a book cover image for 'MENO PLATO' on the left side.
```

**App answer:**

> This learning guide outlines a 30-day plan to study foundational philosophy, starting with ancient philosophy texts like Plato's 'Meno' and 'Euthyphro', progressing through early modern philosophy with Descartes and Hume, and concluding with moral philosophy including works by Mill, Kant, and Singer. It emphasizes critical reading of philosophical arguments, provides a reading list, and recommends resources such as the Stanford Encyclopedia of Philosophy and the 'Philosophize This!' podcast to deepen understanding.

Cited: m_006 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2b_18  (extraction_summary, summary, from ext_dev_08)

**Question:** Summarise this saved learning item (m_035).

```text
Must-mention points:
  - a source-code study of 11 production coding-agent harnesses, plus Omnigent as a meta-harness
  - none of the 11 imports an agent framework or retrieves code with embeddings
  - yields 13 observations, 29 design patterns, 18 recommendations and a 90-line scaffold
Reference facts (what the saved media says):
  - Paper: Harness Engineering: Anatomy, Architecture, and Evolution of Coding Agents (arXiv 2609.00006, July 2026).
  - Source-code study of 11 production coding-agent harnesses (Claude Code, Codex CLI, Gemini CLI, Mistral Vibe, OpenHands, Aider, Mini-SWE-Agent, Hermes, Pi, OpenCode, OpenClaw), plus Omnigent as a meta-harness.
  - None of the 11 imports an agent framework or retrieves code with embeddings (retrieval is deterministic: ripgrep, tree-sitter, glob).
  - Yields 13 observations, 29 design patterns, 18 recommendations and a 90-line scaffold.
Source text (from the saved media, machine-made, may contain recognition errors):
  [m_035] (on-screen) Harness Engineering: Anatomy, Architecture, and Evolution of Coding Agents | (on-screen) Abstract | (on-screen) Across the eleven systems | (on-screen) One quarter, source-diffed | (on-screen) From tool to platform, first half of 2026 | (on-screen) What the study yields | (frame) This is the first page of a research paper titled 'Harness Engineering: Anatomy, Architecture, and Evolution of Coding Agents'. It features text sections including an Abstract, headings for 'Across the eleven systems', 'One quarter, source-diffed', 'From tool to platform, first half of 2026', and 'What the study yields'. There are also five figures (Fig 1 through Fig 5) containing diagrams and charts summarizing the study's findings.
```

**App answer:**

> This research paper titled 'Harness Engineering: Anatomy, Architecture, and Evolution of Coding Agents' presents a study analyzing eleven coding agent systems, discussing their development from tools to platforms projected in early 2026, and summarizing key findings through multiple figures.

Cited: m_035 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2b_19  (extraction_summary, summary, from ext_dev_09)

**Question:** Summarise this saved other item (m_036).

```text
Must-mention points:
  - review of Our Perfect Storm by Carley Fortune, rated 5 stars, 2 spice, 3 brain
  - standalone friends-to-lovers romance
  - Frankie, left on her wedding day, goes on her honeymoon to Tofino with best friend George
Reference facts (what the saved media says):
  - Review of Our Perfect Storm by Carley Fortune: 5 stars, 2 spice, 3 brain.
  - Standalone romance, lifelong best friends to lovers.
  - Frankie is left on her wedding day; two months later her best friend George makes her go on her honeymoon to Tofino.
  - The reviewer's favourite Carley Fortune book; themes: letter writing, forced proximity, healing.
Source text (from the saved media, machine-made, may contain recognition errors):
  [m_036] (on-screen) Our Perfect Storm | (on-screen) Lifelong Friends to Lovers | (on-screen) HE YEARNS | (on-screen) CARLEY FORTUNE #1 New York Times Bestselling Author Our Perfect Storm a novel | (on-screen) 5⭐ 2🌶️ 3🧠 | (on-screen) Standalone Romance | (on-screen) • My FAVORITE Carley Fortune book by far!!! • Lifelong Best Friends to Lovers • FMC, Frankie, is left on her wedding day and 2 months later, her best friend (MMC - George), forces her to get out of the house and go on her honeymoon to Tofino • He wears glasses, is muscley, &has yearned for her for 20+ years!!! • Letter writing, forced proximity, healing | (on-screen) @gabikozreads | (frame) A book review infographic titled 'Our Perfect Storm'. It features the book cover in the center, with a list of tropes and plot points below, and a rating scale using star, chili pepper, and brain icons to the right.
```

**App answer:**

> Our Perfect Storm is a standalone romance novel by Carley Fortune, featuring a lifelong friends to lovers storyline where the female main character, Frankie, is left on her wedding day and later goes on a honeymoon to Tofino with her best friend George, who has secretly yearned for her for over 20 years. The story includes themes of letter writing, forced proximity, and healing.

Cited: m_036 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2b_20  (extraction_summary, summary, from ext_dev_10)

**Question:** Summarise this saved travel item (m_012).

```text
Must-mention points:
  - a group trip to Northeast India beyond Meghalaya
  - Tawang in Arunachal Pradesh: snow peaks, Sangti Valley, Jung Waterfalls and Bum La Pass at the border
  - a national park in Assam with one-horned rhinoceros
Reference facts (what the saved media says):
  - a group trip to Northeast India beyond Meghalaya
  - Tawang in Arunachal Pradesh: snow peaks, Sangti Valley, Jung Waterfalls and Bum La Pass at the border
  - a national park in Assam with one-horned rhinoceros
  - destination: Northeast India (Arunachal Pradesh and Assam)
  - places_list: tawang; sangti valley; jung waterfalls; bum la pass; kaziranga national park
  - activities_list: watching sunrise and sunset over the himalayas; jungle safari; seeing one-horned rhinoceros
Source text (from the saved media, machine-made, may contain recognition errors):
  [m_012] (frame) A close-up, fast-motion vertical shot of a waterfall cascading down. | (speech) Did you know that North East is not just about Meghalaya? | (on-screen) Did you know | (frame) A high-altitude aerial view of a landscape with green hills and a small settlement. | (on-screen) Did you know Northeast | (frame) An aerial view showing a rocky cliffside and green mountain terrain with a small figure seated on the edge. | (on-screen) Did you know Northeast isn't | (on-screen) Did you know Northeast isn't just about exoticampadventures Follow | (frame) An aerial view of green agricultural fields and a path winding through them. | (on-screen) Did you know Northeast isn't just about Meghalaya exoticampadventures Follow | (frame) An aerial view of green agricultural fields and a path winding through them with text overlaid. | (frame) A view of a settlement partially obscured by low-hanging clouds over a mountain range. | (speech) There is a hidden world waiting beyond the popular trials. | (on-screen) exoticampadventures Following | (frame) A blurry, motion-filled view of a snowy or white mountainous landscape. | (on-screen) There | (on-screen) exoticampadventures | (on-screen) Following | (frame) A view from inside a moving vehicle driving on a snow-covered road between snowy mountains. A car is ahead on the road. | (on-screen) There is a | (on-screen) Hidden | (frame) A view from inside a moving vehicle driving on a snow-covered road between snowy mountains, with text overlay in the center. | (on-screen) World | (on-screen) waiting | (on-screen) waiting beyond the | (on-screen) popular | (speech) First stop, Tawang, Arunachal Pradesh. | (on-screen) BORDER ROADS ORGANISATION | (on-screen) GATEWAY TO TAWANG | (on-screen) First stop | (frame) A person with a yellow backpack and a yellow knit hat walks towards a large colorful arched gateway labelled 'BORDER ROADS ORGANISATION'. | (on-screen) Tawang | (on-screen) (Arunachal Pradesh) | (on-screen) (Arunachal Pra | (speech) Picture this, you are standing at 10,000 feet and above, | (frame) A person in a blue jacket and a white pom-pom hat stands looking at a lake surrounded by dry terrain and distant mountains partially covered by clouds. | (frame) A side profile view of a person wearing a white beanie and a light blue winter jacket, looking towards a lake and mountains in the distance. | (frame) A side profile view of the same person from the previous frame, looking slightly more towards the left. | (frame) The person from the previous frames, looking towards the left with eyes closed, standing in a mountain landscape. | (frame) A person in a yellow jacket and black pants walking away from the camera through a snow-covered valley surrounded by mountains. | (on-screen) Follow | (frame) The person in the yellow jacket walking through snow, with an Instagram-style follow button overlay. | (speech) surrounded by snow-capped peaks. | (on-screen) Surrounded by Snow cap Peaks | (frame) The person in the yellow jacket walking through snow, with an Instagram-style follow button overlay and the text 'Surrounded by Snow cap Peaks' centered. | (frame) The person in the yellow jacket walking through snow, with an Instagram-style follow button showing 'Following' and the text 'Surrounded by Snow cap Peaks' centered. | (speech) Freya flags dance in the wind. | (frame) A close-up view of colorful prayer flags on a wire, with a lake and mountains in the background and the text 'Surrounded by Snow cap Peaks' overlaid. | (frame) A pathway lined with colorful prayer flags leads towards a mountain range with a lake on the left. | (speech) Monks stroll through ancient monasteries. | (frame) A blurry transition shot containing motion blur. | (on-screen) PEPSI | (frame) A person wearing a traditional maroon monastic robe walks past a Pepsi-branded advertisement sign.
```

**App answer:**

> This travel video showcases the hidden wonders of Northeast India beyond Meghalaya, featuring destinations such as Tawang in Arunachal Pradesh with its snow-capped peaks, ancient monasteries, and prayer flags, as well as Assam's Kaziranga National Park, home to the famous one-horned rhinoceros, elephants, tigers, and diverse birdlife. The journey includes visits to Sangthi Valley, Jung Waterfalls, and Bum La Pass at the border, offering a blend of culture, adventure, and wildlife experiences in a well-organized group trip by Exotic Camp.

Cited: m_012 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---
