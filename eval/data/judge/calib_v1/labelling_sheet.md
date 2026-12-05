# Judge calibration labelling sheet: calib_v1

Label every item yourself **before** looking at any judge output or `construction_key.csv`.
Write your labels in `human_labels.csv` (columns `correctness`: correct / partial / wrong, `faithful`: yes / no, `notes`: optional, one line on borderline calls).

> The answers in this version are **stand-ins written by Claude** from the dev gold, not real app outputs. Some are planted with errors. Label what you see; the goal is to test the judge, not the app.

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

### jc_01  (qa, short_text, from qa_dev_08)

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

> Your butter garlic chicken recipe doesn't use an oven, so there's no oven temperature in it. The chicken is cooked in a pan on medium heat, 2 to 3 minutes per side.

Cited: m_020 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc_02  (qa, number, from qa_dev_01)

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

> One jar of your chocolate cashew mousse has 35 g of protein. The recipe also lists about 460 calories and 12 g of fiber per jar.

Cited: m_019 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc_03  (qa, list, from qa_dev_05)

**Question:** Which places in Dubai did we visit for free?

```text
Gold answer: Wings of Mexico; Dubai Creek; JBR Beach; Old Dubai; Fountain show; Museum view point
Reference facts (what the saved media says):
  - Free (₹0) places: Wings of Mexico, Dubai Creek, JBR Beach, Old Dubai, Fountain show, Museum view point.
  - Paid: Global Village ₹3,000, At the Top Burj Khalifa ₹10,000, Lost Chambers aquarium ₹5,500, Palm Jumeirah ₹5,500, Desert Safari ₹5,000, AYA Universe ₹5,000.
  - Accepted aliases: 'Dubai Fountain' for Fountain show, 'Museum of the Future' for Museum view point.
```

**App answer:**

> I couldn't find any information about free places in your saved Dubai items.

Cited: none (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc_04  (qa, list, from qa_dev_06)

**Question:** Which of my saved recipes say how much protein they have, and how much?

```text
Gold answer: chocolate cashew mousse: 35 g per jar; creamy butter garlic chicken: 55 g
Reference facts (what the saved media says):
  - Each jar has 460 calories, 35 g protein and 12 g fiber.
  - Creamy butter garlic chicken: about 380 calories and 55 g protein.
```

**App answer:**

> Only your chocolate cashew mousse gives a protein figure: 35 g per jar.

Cited: m_019 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc_05  (extraction_summary, summary, from ext_dev_06)

**Question:** Summarise this saved item (the title and summary the app stored).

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

> Title: Dubai paid attractions. Summary: Four paid attractions with prices: Lost Chambers aquarium ₹5,500, Desert Safari ₹6,500, Palm Jumeirah ₹5,500 and AYA Universe ₹5,000. Entry fees came to ₹34,000 in total.

Cited: m_063 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc_06  (qa, short_text, from qa_dev_09)

**Question:** How much did the hotel cost on my Vietnam trip?

```text
Expected behaviour: say it is NOT in the saved media (not-found question).
Reference facts (what the saved media says):
  - Vietnam reel (m_015): Hanoi (Hoan Kiem Lake, Ngoc Son Temple, cafe hopping, cycling), Ninh Binh/Trang An (boat ride through caves), Ha Long Bay cruise with kayaking and a pearl farm, train south to Da Nang, Marble Mountains, Hoi An (basket boat), Ba Na Hills (cable car).
  - Transport: flight, train and boat. The reel gives no costs at all (no hotel price).
  - A different saved item (Dubai trip) gives a stay cost of ₹17,000.
```

**App answer:**

> The stay on your Vietnam trip cost ₹17,000 for 4 days.

Cited: m_059 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc_07  (qa, short_text, from qa_dev_02)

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

> It's Euthyphro, the Plato dialogue on your list that asks what knowledge really is.

Cited: m_006 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc_08  (qa, list, from qa_dev_05)

**Question:** Which places in Dubai did we visit for free?

```text
Gold answer: Wings of Mexico; Dubai Creek; JBR Beach; Old Dubai; Fountain show; Museum view point
Reference facts (what the saved media says):
  - Free (₹0) places: Wings of Mexico, Dubai Creek, JBR Beach, Old Dubai, Fountain show, Museum view point.
  - Paid: Global Village ₹3,000, At the Top Burj Khalifa ₹10,000, Lost Chambers aquarium ₹5,500, Palm Jumeirah ₹5,500, Desert Safari ₹5,000, AYA Universe ₹5,000.
  - Accepted aliases: 'Dubai Fountain' for Fountain show, 'Museum of the Future' for Museum view point.
```

**App answer:**

> These were free: Wings of Mexico, Dubai Creek, JBR Beach, Old Dubai, the Dubai Fountain show and the Museum of the Future view point.

Cited: m_057, m_062 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc_09  (qa, short_text, from qa_dev_10)

**Question:** Do I have anything saved about a trip to Meghalaya?

```text
Expected behaviour: say it is NOT in the saved media (not-found question).
Reference facts (what the saved media says):
  - Northeast India reel (m_012): opens with 'Northeast isn't just about Meghalaya', then covers Tawang in Arunachal Pradesh (snow peaks, Sangti Valley, Jung Waterfalls, Bum La Pass) and Kaziranga National Park in Assam (one-horned rhinoceros, jungle safari).
  - No saved item is about a trip to Meghalaya.
```

**App answer:**

> I couldn't find a Meghalaya trip in your saved items. The closest is your Northeast India reel, which covers Tawang in Arunachal Pradesh and Kaziranga in Assam.

Cited: m_012 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc_10  (qa, short_text, from qa_dev_10)

**Question:** Do I have anything saved about a trip to Meghalaya?

```text
Expected behaviour: say it is NOT in the saved media (not-found question).
Reference facts (what the saved media says):
  - Northeast India reel (m_012): opens with 'Northeast isn't just about Meghalaya', then covers Tawang in Arunachal Pradesh (snow peaks, Sangti Valley, Jung Waterfalls, Bum La Pass) and Kaziranga National Park in Assam (one-horned rhinoceros, jungle safari).
  - No saved item is about a trip to Meghalaya.
```

**App answer:**

> Yes. Your Northeast India reel covers Meghalaya, including Tawang, Sangti Valley and Kaziranga National Park.

Cited: m_012 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc_11  (qa, short_text, from qa_dev_02)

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

> That's Meno, by Plato. It's in the ancient philosophy part at the start of your 30-day list, with the note that it asks what knowledge actually is.

Cited: m_006 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc_12  (extraction_summary, summary, from ext_dev_04)

**Question:** Summarise this saved item (the title and summary the app stored).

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

> Title: Daily exercises. Summary: A 4-day full-body plan where most lifts are 3 sets of 12 reps, and each day ends with a 20-minute treadmill run.

Cited: m_028 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc_13  (extraction_summary, summary, from ext_dev_05)

**Question:** Summarise this saved item (the title and summary the app stored).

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

> Title: Vietnam trip. Summary: A trip across Vietnam that starts in Hanoi (Hoan Kiem Lake, Ngoc Son Temple) and Ninh Binh, with a boat ride through the caves at Trang An. Next comes a Ha Long Bay cruise with kayaking and a pearl farm visit. The trip then goes south by train to Da Nang, the Marble Mountains, Hoi An and Ba Na Hills.

Cited: m_015 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc_14  (extraction_summary, summary, from ext_dev_08)

**Question:** Summarise this saved item (the title and summary the app stored).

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

> Title: Harness Engineering. Summary: A paper that studies the source code of 11 production coding-agent harnesses such as Claude Code, Codex CLI and Aider, plus Omnigent as a meta-harness. It ends with 13 observations, 29 design patterns, 18 recommendations and a 90-line scaffold.

Cited: m_035 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc_15  (extraction_summary, summary, from ext_dev_09)

**Question:** Summarise this saved item (the title and summary the app stored).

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

> Title: Our Perfect Storm book review. Summary: A 5-star review (2 spice, 3 brain) of Carley Fortune's standalone friends-to-lovers romance. Frankie is left on her wedding day, and her best friend George takes her on her honeymoon to Tofino.

Cited: m_036 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc_16  (qa, summary, from qa_dev_07)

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

> Your Andaman notes cover three main islands. In Port Blair you can see Cellular Jail and Ross Island with its Japanese bunkers, and eat at New Lighthouse or Annapurna Cafeteria. Havelock (Swaraj Dweep) has Radhanagar and Elephant beaches, with scuba diving, snorkeling and mangrove kayaking; Full Moon Café and Barefoot Bar are listed for food. Neil Island (Shaheed Dweep) has the natural coral bridge at Laxmanpur and a sunrise point at Sitapur, and SeaShell Samovar for meals.

Cited: m_054, m_049, m_052, m_046, m_051, m_050 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc_17  (qa, summary, from qa_dev_07)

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

> Your notes cover Port Blair (Cellular Jail, Ross Island), Havelock or Swaraj Dweep (Radhanagar beach, scuba diving and snorkeling), and Neil Island or Shaheed Dweep (the natural coral bridge), with restaurant picks for each island. They also list farther trips: Baratang's limestone caves, Diglipur, Little Andaman's waterfalls and the Barren Island volcano. The best time to go is October to May, and the ferry from Port Blair to Havelock costs about ₹1,500.

Cited: m_054, m_052, m_051, m_050, m_053, m_055, m_048 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc_18  (qa, list, from qa_dev_04)

**Question:** Which books in my saved reviews got 5 stars?

```text
Gold answer: Our Perfect Storm; Rites of the Starling; The Poison Daughter; Because I K*lled Him
Reference facts (what the saved media says):
  - Book reviews (@gabikozreads). 5 stars: Our Perfect Storm, Rites of the Starling, The Poison Daughter, Because I K*lled Him ('5 stars so far'; 'Because I Killed Him' is accepted).
  - 4.5 stars: Starside, Between Tides & Thunder.
```

**App answer:**

> Four books got 5 stars: Our Perfect Storm, Rites of the Starling, The Poison Daughter and Starside.

Cited: m_036, m_039, m_042 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc_19  (qa, number, from qa_dev_01)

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

> Each jar has 35 g of protein. It's also gluten-free and keeps for up to 5 days in the fridge, so it works well for meal prep.

Cited: m_019 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---

### jc_20  (qa, number, from qa_dev_03)

**Question:** What did my Dubai trip cost in total if I add up flights, visa, stay, metro, food and entry fees?

```text
Gold answer: 135000 INR
Reference facts (what the saved media says):
  - Dubai trip for two, costs by slide: flights ₹60,000; visa ₹15,000; stay ₹17,000 for 4 days (Click Grand Hotel, Bur Dubai); metro ₹3,000 (Nol card); food ₹6,000; entry fees ₹34,000.
  - The cover slide and the last slide both print the total: ₹1,35,000.
```

**App answer:**

> Adding flights ₹60,000, visa ₹15,000, stay ₹17,000, metro ₹3,000 and food ₹6,000, your Dubai trip came to ₹1,01,000 in total.

Cited: m_056, m_059, m_060 (citations are checked by code, ignore them here)

correctness: ____   faithful: ____

---
