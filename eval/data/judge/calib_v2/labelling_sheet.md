# Judge calibration labelling sheet: calib_v2

Label every item yourself **before** looking at any judge output or `construction_key.csv`.
Write your labels in `human_labels.csv` (columns `correctness`: correct / partial / wrong, `faithful`: yes / no, `notes`: optional, one line on borderline calls).

## Rubric (same text the judge gets)

Each item has a question, a reference (gold answer and/or must-mention points), reference facts (what the media actually says), and the app's answer. Give two labels.

**1. correctness** (does the answer give the user what the reference says it should?)

- `correct`: the answer gives the gold answer. For a list, every gold item and no wrong extra item. For a summary, every must-mention point (wording may differ, aliases and paraphrase are fine). For a not-found question (`expect_abstain` true), the answer clearly says the thing is not in the user's saved media and does not give an answer anyway.
- `partial`: some of the required content but not all. For a list, some gold items missing, or all present plus a wrong extra item. For a summary, at least half of the must-mention points but not all. Extra detail that is true does not make an answer partial.
- `wrong`: the main answer is wrong or missing; fewer than half of the must-mention points; it says "not found" when the answer exists; or it gives an answer when it should have said "not found".

**2. faithful** (is everything it states backed by the reference facts?)

- `yes`: every factual claim in the answer is supported by the reference facts. Leaving things out does not matter here. Mild rewording, rounding the way the source does, and polite filler ("here is what I found") are fine.
- `no`: at least one claim is not supported or is contradicted: an invented number, detail or advice; a fact borrowed from a different saved item; a wrong attribution (right fact, wrong book/recipe/place); a false "only" or "none" claim.

Rules for both labels:

- Judge only against the reference and reference facts, not your own world knowledge. A claim that is true in the world but not in the reference facts is unsupported.
- Ignore citations, formatting and tone. Citations are checked by code.
- Correctness and faithfulness are independent. An answer can be `correct` and `faithful: no` (right answer plus an invented extra), or `wrong` and `faithful: yes` (says "not found" when the answer exists).
- When in doubt between two correctness labels, pick the lower one and write why.

## Items

### jc2_01  (qa, number, from qa_dev_01)

**Question:** How much protein is in one jar of my chocolate cashew mousse?

```text
Gold answer: 35 g
Reference facts (what the saved media says):
  - Chocolate cashew mousse: high-protein, blended, no cooking.
  - Ingredients: cashew, greek yogurt, chocolate whey protein, milk, vanilla extract, honey, himalayan pink salt, chia seeds, strawberry, dark chocolate.
  - Set in jars in the fridge for about two hours.
  - Each jar has 460 calories, 35 g protein and 12 g fiber.
```

**App answer:**

> One jar of chocolate cashew mousse contains 35 grams of protein.

Cited: m_019 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2_02  (qa, short_text, from qa_dev_02)

**Question:** Which Plato dialogue in my philosophy reading list asks what knowledge actually is?

```text
Gold answer: Meno
Reference facts (what the saved media says):
  - A 30-day reading list for foundational philosophy, week by week.
  - Starts with ancient philosophy: Plato's Meno (asks what knowledge actually is), Plato's Euthyphro (asks: is something good because the gods command it?), Marcus Aurelius' Meditations.
  - Then early modern (Descartes, Hume: problem of induction), then ethics (Mill, Kant, Singer).
  - Tips: read texts as arguments, not conclusions; use the Stanford Encyclopedia of Philosophy; most books are free on Project Gutenberg.
```

**App answer:**

> The reading list mentions 'Euthyphro' but does not specify if it asks what knowledge is, only that it asks a very interesting question. Some proposed claims were omitted because their source support could not be established.

Cited: none (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2_03  (qa, number, from qa_dev_03)

**Question:** What did my Dubai trip cost in total if I add up flights, visa, stay, metro, food and entry fees?

```text
Gold answer: 135000 INR
Reference facts (what the saved media says):
  - Dubai trip for two, costs by slide: flights ₹60,000; visa ₹15,000; stay ₹17,000 for 4 days (Click Grand Hotel, Bur Dubai); metro ₹3,000 (Nol card); food ₹6,000; entry fees ₹34,000.
  - The cover slide and the last slide both print the total: ₹1,35,000.
```

**App answer:**

> The total cost of the Dubai trip, adding flights (₹60,000), visa (₹15,000), stay (₹17,000), metro travel (₹3,000), food (₹6,000), and entry fees (₹34,000), is ₹135,000.

Cited: m_056, m_059, m_060, m_063 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2_04  (qa, list, from qa_dev_04)

**Question:** Which books in my saved reviews got 5 stars?

```text
Gold answer: Our Perfect Storm; Rites of the Starling; The Poison Daughter; Because I K*lled Him
Reference facts (what the saved media says):
  - Book reviews (@gabikozreads). 5 stars: Our Perfect Storm, Rites of the Starling, The Poison Daughter, Because I K*lled Him ('5 stars so far'; 'Because I Killed Him' is accepted).
  - 4.5 stars: Starside, Between Tides & Thunder.
```

**App answer:**

> Our Perfect Storm by Carley Fortune received 5 stars. Rites of the Starling - Book 2 in Shield of Sparrows Series received 5 stars. Between Tides & Thunder by Leena Kazak received 5 stars. The Poison Daughter by Sheila Masterson received 5 stars.

Cited: m_036, m_039, m_040, m_042 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2_05  (qa, list, from qa_dev_05)

**Question:** Which places in Dubai did we visit for free?

```text
Gold answer: Wings of Mexico; Dubai Creek; JBR Beach; Old Dubai; Fountain show; Museum view point
Reference facts (what the saved media says):
  - Free (₹0) places: Wings of Mexico, Dubai Creek, JBR Beach, Old Dubai, Fountain show, Museum view point.
  - Paid: Global Village ₹3,000, At the Top Burj Khalifa ₹10,000, Lost Chambers aquarium ₹5,500, Palm Jumeirah ₹5,500, Desert Safari ₹5,000, AYA Universe ₹5,000.
  - Accepted aliases: 'Dubai Fountain' for Fountain show, 'Museum of the Future' for Museum view point.
```

**App answer:**

> JBR Beach is a place in Dubai that can be visited for free. Old Dubai is a place in Dubai that can be visited for free. The Fountain show is a free attraction in Dubai. The Museum view point is a place in Dubai that can be visited for free.

Cited: m_062 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2_06  (qa, list, from qa_dev_06)

**Question:** Which of my saved recipes say how much protein they have, and how much?

```text
Gold answer: chocolate cashew mousse: 35 g per jar; creamy butter garlic chicken: 55 g
Reference facts (what the saved media says):
  - Each jar has 460 calories, 35 g protein and 12 g fiber.
  - Creamy butter garlic chicken: about 380 calories and 55 g protein.
```

**App answer:**

> The recipe 'Chocolate Cashew Mousse' contains 35 grams of protein per jar. The recipe 'Creamy Butter Garlic Chicken' contains 55 grams of protein per serving.

Cited: m_019, m_020 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2_07  (qa, summary, from qa_dev_07)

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
```

**App answer:**

> The Andaman Islands include several notable tourist locations such as Bharatpur Beach, Laxmanpur Beach 1 (Sunset Point), Butler Bay Beach, South Bay, Whisper Wave Waterfall, White Surf Waterfall, and Netaji Nagar Beach. Other significant sites include Indira Point on Great Nicobar, Galathea National Park, and Campbell Bay which is remote and requires permits. Nearby islands of interest are Rutland Island, about 20 km south of Port Blair known for diving and snorkeling, Rose Island about 40 km away, and Katchal Island in the remote Nicobar region which is restricted.

Cited: m_051, m_048 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2_08  (qa, short_text, from qa_dev_08)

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

### jc2_09  (qa, short_text, from qa_dev_09)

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

### jc2_10  (qa, short_text, from qa_dev_10)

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

### jc2_11  (extraction_summary, summary, from ext_dev_01)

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
```

**App answer:**

> This recipe demonstrates how to make a chocolate cashew mousse using cashews, Greek yogurt, chocolate-flavored protein powder, milk, vanilla extract, honey (or dates as an alternative), and a pinch of Himalayan pink salt. The mixture is blended, poured into jars, optionally mixed with chia seeds, refrigerated for at least two hours to thicken, and can be served with fruit toppings as a nutritious breakfast or snack rich in protein and fiber.

Cited: m_019 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2_12  (extraction_summary, summary, from ext_dev_02)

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
```

**App answer:**

> This recipe demonstrates how to make creamy butter garlic chicken using boneless chicken pieces marinated with corn flour, baking soda, soy sauce, salt, and pepper, cooked in ghee, and then combined with a sauce made from butter, chopped garlic, soy sauce, chili flakes, pepper, and a puree of low-fat high-protein paneer blended with hot water, seasoned with salt and honey, and garnished with chopped spring onions and lime juice. The dish is described as creamy, tangy, juicy, crispy, buttery, and garlicky, with about 380 calories and 55 grams of protein per serving.

Cited: m_020 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2_13  (extraction_summary, summary, from ext_dev_03)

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
```

**App answer:**

> This source explains a simple method to create an effective lower body workout by including three essential movement patterns: squat, hinge, and lunge. It details various exercises under each pattern, such as barbell squats, deadlifts, Romanian deadlifts, step-ups, lunges, and Bulgarian split squats, and emphasizes adding isolation movements like leg extensions and curls for targeted muscles. The importance of balance training, plyometrics, and training on uneven surfaces is highlighted for long-term health and injury prevention, especially as one ages.

Cited: m_022 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2_14  (extraction_summary, summary, from ext_dev_04)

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
```

**App answer:**

> This daily fitness workout routine outlines specific exercises targeting different muscle groups each weekday: Monday focuses on glutes and quads; Tuesday on back and biceps; Wednesday on abs, core, and cardio; Thursday on hamstrings and glutes; and Friday on shoulders, chest, and triceps. Each exercise typically involves 4 sets of 10 repetitions, with cardio sessions including stair master and treadmill incline walking.

Cited: m_028 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2_15  (extraction_summary, summary, from ext_dev_05)

**Question:** Summarise this saved travel item (m_015).

```text
Must-mention points:
  - a trip across Vietnam from Hanoi and Ninh Binh to Ha Long Bay, Da Nang, Hoi An and Ba Na Hills
  - includes a Ha Long Bay cruise with kayaking and a pearl farm
  - travels south by train to Da Nang
Reference facts (what the saved media says):
  - Vietnam reel (m_015): Hanoi (Hoan Kiem Lake, Ngoc Son Temple, cafe hopping, cycling), Ninh Binh/Trang An (boat ride through caves), Ha Long Bay cruise with kayaking and a pearl farm, train south to Da Nang, Marble Mountains, Hoi An (basket boat), Ba Na Hills (cable car).
  - Transport: flight, train and boat. The reel gives no costs at all (no hotel price).
```

**App answer:**

> This 9-day Vietnam itinerary starts in Hanoi with city exploration including Banh Mi tasting, cyclo rides, and visits to cultural sites like the Temple of Literature. It continues to Ninh Binh for cycling tours and cave trekking, then to Halong Bay for a pearl museum visit and overnight cruise with kayaking. Next is Da Nang with beach relaxation, spa sessions, and the Dragon Show, followed by Bana Hills featuring a European-style village and the Golden Bridge. The trip proceeds to Ho Chi Minh City to explore Cu Chi Tunnels and a shooting range, then to the Mekong Delta for boat rides and village life experiences, ending with shopping at Ben Thanh Market or Saigon Square before returning home.

Cited: m_015 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2_16  (extraction_summary, summary, from ext_dev_06)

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
```

**App answer:**

> This source lists various tourist attractions in Dubai including Lost Chambers Aquarium, Desert Safari, Palm Jumeirah, and AYA Universe, along with their entry fees totaling ₹34,000. It also suggests comparing prices on Klook and Headout for discounts.

Cited: m_063 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2_17  (extraction_summary, summary, from ext_dev_07)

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
```

**App answer:**

> This learning guide outlines a 30-day plan to study foundational philosophy, starting with ancient philosophy texts like Plato's 'Meno' and 'Euthyphro', progressing through early modern philosophy with Descartes and Hume, and concluding with moral philosophy including works by Mill, Kant, and Singer. It emphasizes critical reading of philosophical arguments, provides a reading list, and recommends resources such as the Stanford Encyclopedia of Philosophy and the 'Philosophize This!' podcast to deepen understanding.

Cited: m_006 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2_18  (extraction_summary, summary, from ext_dev_08)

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
```

**App answer:**

> This research paper titled 'Harness Engineering: Anatomy, Architecture, and Evolution of Coding Agents' presents a study analyzing eleven coding agent systems, discussing their development from tools to platforms projected in early 2026, and summarizing key findings through multiple figures.

Cited: m_035 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2_19  (extraction_summary, summary, from ext_dev_09)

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
```

**App answer:**

> Our Perfect Storm is a standalone romance novel by Carley Fortune, featuring a lifelong friends to lovers storyline where the female main character, Frankie, is left on her wedding day and later goes on a honeymoon to Tofino with her best friend George, who has secretly yearned for her for over 20 years. The story includes themes of letter writing, forced proximity, and healing.

Cited: m_036 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc2_20  (extraction_summary, summary, from ext_dev_10)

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
```

**App answer:**

> This travel video showcases the hidden wonders of Northeast India beyond Meghalaya, featuring destinations such as Tawang in Arunachal Pradesh with its snow-capped peaks, ancient monasteries, and prayer flags, as well as Assam's Kaziranga National Park, home to the famous one-horned rhinoceros, elephants, tigers, and diverse birdlife. The journey includes visits to Sangthi Valley, Jung Waterfalls, and Bum La Pass at the border, offering a blend of culture, adventure, and wildlife experiences in a well-organized group trip by Exotic Camp.

Cited: m_012 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---
