# Dev extraction drafts: review sheet

Status: all 10 are `draft` (labeller `claude-draft`). Check each against the media, edit, then set `status` to `final` and `labeller` to your name.

## ext_dev_01 · m_019 · food
**Title:** Chocolate cashew mousse

**Summary points:**
- high-protein chocolate cashew mousse blended, no cooking
- set in jars in the fridge for about two hours
- each jar has 460 calories, 35 g protein and 12 g fiber

**Fields:**
- `dish_name`: chocolate cashew mousse
- `ingredients_list`: cashew, greek yogurt, chocolate whey protein, milk, vanilla extract, honey, himalayan pink salt, chia seeds, strawberry, dark chocolate
- `preparation_list`: add cashews, greek yogurt, chocolate whey, milk, vanilla extract, honey and pink salt to a blender, blend it, pour into jars, add chia seeds and mix, close the jars and keep in the fridge for about two hours, top with fruit or dark chocolate
- `equipment_list`: blender, jar
- `cooking_time`: null

**Evidence:** `dish_name` visible_text "Chocolate cashew mousse"; `ingredients_list` visible_text "Cashews"; `preparation_list` visible_text "Blend it."; `equipment_list` visual "Ninja blender jug being blended"

**Check:** Captions are burned-in subtitles; I sampled 1 frame per second, so check quantities in the audio. 'dates instead' is said as an alternative to honey: I left dates out. Strawberry and dark chocolate are toppings: keep or drop. cooking_time left null because there is no cooking; fridge time (two hours) is in preparation_list. Log this in ambiguity_log.

## ext_dev_02 · m_020 · food
**Title:** Creamy butter garlic chicken

**Summary points:**
- pan-fried chicken in a creamy sauce made from a high-protein paneer puree
- about 380 calories and 55 g protein
- chicken is coated in cornflour, baking soda, soy sauce and pepper before cooking

**Fields:**
- `dish_name`: creamy butter garlic chicken
- `ingredients_list`: chicken thigh, cornflour, baking soda, soy sauce, pepper, oil, butter, garlic, high-protein paneer, honey, spring onion, lime juice
- `preparation_list`: mix the chicken with cornflour, a pinch of baking soda, soy sauce and pepper, brush the pan with a little oil and heat on medium, cook the chicken 2 to 3 minutes on each side, about 15 minutes in total, then take it out, add 2 tablespoons of butter and lots of chopped garlic to the pan, add soy sauce, reduce the flame and stir in a smooth puree of high-protein paneer, season and add a drizzle of honey, add the fried chicken back and mix, finish with spring onions and lime juice
- `equipment_list`: pan, brush
- `cooking_time`: 15 minutes

**Evidence:** `dish_name` visible_text "creamy chicken"; `ingredients_list` visible_text "cornflour,"; `preparation_list` visible_text "2 to 3 minutes"; `cooking_time` visible_text "15 minutes"; `equipment_list` visual "pan brushed with oil using a pastry brush"

**Check:** Not reviewed after 1:15 (looks like tasting): check. Check what 'All I have is ...' (0:28) and 'a little ...' (0:51) refer to. cooking_time '15 minutes' is the chicken's cook time, not the whole dish: keep or null. Coriander appears only in the borrowed intro clip, so I left it out. Dish name: you wrote 'creamy butter garlic'; captions only say 'creamy chicken'.

## ext_dev_03 · m_022 · fitness
**Title:** How to build a lower body workout

**Summary points:**
- build a lower body workout from movement patterns: squat, hinge, lunge, isolation, balance and plyometrics
- include at least one exercise from each pattern
- plyometrics such as squat jumps train joints to absorb impact

**Fields:**
- `workout_name`: lower body workout
- `exercises_list`: leg press, hack squat, belt squat, deadlift, romanian deadlift, hip thrust, step up, lunge, bulgarian split squat, single leg squat, leg extension, leg curl, hip abduction, hip adduction, single leg deadlift, squat jump, box jump, jumping lunge
- `sets`: null
- `repetitions`: null
- `duration`: null
- `equipment_list`: barbell, dumbbell

**Evidence:** `workout_name` visible_text "body workout"; `exercises_list` visible_text "Bulgarian split squats"; `equipment_list` visible_text "DB / BB"

**Check:** Handwritten chart plus spoken captions. Speech also names super squats and axe squats (machine-based squats): add if you want. Machines (leg press, hack squat, belt squat) could also go in equipment_list: decide one rule. No sets, reps or duration are given, which tests the null rule.

## ext_dev_04 · m_028 · fitness
**Title:** Daily exercises

**Summary points:**
- a 5-day split: glutes & quads, back & biceps, abs/core/cardio, hamstrings & glutes, shoulders/chest/triceps
- most lifts are 4 sets of 10
- abs are 20 seconds each and cardio is stair master 25 min and incline treadmill walk 30 min

**Fields:**
- `workout_name`: daily exercises
- `exercises_list`: hip thrust, bulgarian split squat, glute kickback, hamstring curl, leg extension, lunge, lat pulldown, single arm cable row, bicep curl, bench press, dumbbell overhead press, hollow hold, flutter kick, tuck up, plank, stair master, incline treadmill walk, romanian deadlift, single leg hip thrust, back extension, dumbbell bench press, dumbbell lateral raise, rear delt pull, tricep pulldown, pull up
- `sets`: null
- `repetitions`: null
- `duration`: null
- `equipment_list`: dumbbell, cable, stair master, treadmill

**Evidence:** `workout_name` visible_text "DAILY EXERCISES"; `exercises_list` visible_text "hip thrusts 4x10"; `equipment_list` visible_text "DB overhead press 4x10"

**Check:** Mixed-sets case: lifts are 4x10 but abs are timed (20 sec, plank 1 min) and cardio is 25/30 min, so sets/reps/duration are null by the guide rule. Alternative: sets '4', repetitions '10'. Decide and log it. Repeated exercises (hamstring curls, glute kickbacks, DB overhead press) are listed once.

## ext_dev_05 · m_015 · travel
**Title:** Vietnam trip

**Summary points:**
- a trip across Vietnam from Hanoi and Ninh Binh to Ha Long Bay, Da Nang, Hoi An and Ba Na Hills
- includes a Ha Long Bay cruise with kayaking and a pearl farm
- travels south by train to Da Nang

**Fields:**
- `destination`: Vietnam
- `places_list`: hanoi, hoan kiem lake, ngoc son temple, ninh binh, trang an, ha long bay, da nang, marble mountains, hoi an, ba na hills
- `activities_list`: cycling, boat ride through caves, cafe hopping, ha long bay cruise, pearl farm visit, kayaking, beach, basket boat ride, cable car ride
- `transport`: flight, train and boat
- `cost`: null
- `best_time`: null

**Evidence:** `places_list` visible_text "Hoab kiem lake"; `activities_list` visual "two people kayaking in a bay with limestone islands"; `destination` visual "red Vietnamese flags along a street"

**Check:** Mostly from visuals plus your inventory notes; there are few on-screen labels and I could not transcribe the audio. Check the speech for transport, cost and best time. Last 20 s look like Ho Chi Minh City (Cu Chi tunnels, Mekong boat, market) but nothing names it: add only if the audio says so. Destination evidence is weak: replace with a spoken span.

## ext_dev_06 · m_063 · travel
**Title:** Dubai paid attractions

**Summary points:**
- 4 paid attractions in Dubai with prices: Lost Chambers aquarium ₹5,500, Desert Safari ₹5,000, Palm Jumeirah ₹5,500, AYA Universe ₹5,000
- total entry fees for the trip were ₹34,000
- tip: compare prices on Klook and Headout for discounts

**Fields:**
- `destination`: Dubai
- `places_list`: lost chambers aquarium, palm jumeirah, aya universe
- `activities_list`: desert safari
- `transport`: null
- `cost`: ₹34,000 total entry fees
- `best_time`: null

**Evidence:** `places_list` visible_text "Lost chambers acquarium"; `activities_list` visible_text "Desert Safari"; `cost` visible_text "Total entry fees ₹34,000"; `destination` visual "desert dunes and Palm Jumeirah view (Dubai not written on this slide)"

**Check:** Dubai is not written on this slide (it is on the cover m_061), so destination tests whether the app infers it: keep 'Dubai' or set null. The ₹34,000 total also covers Global Village and Burj Khalifa from m_057, so the 4 prices here add up to only ₹21,000: a good trap. No transport or best time: tests the null rule.

## ext_dev_07 · m_006 · learning
**Title:** 30 days to learn foundational philosophy

**Summary points:**
- a 30-day reading list for foundational philosophy, week by week
- starts with ancient philosophy (Plato's Meno and Euthyphro, Marcus Aurelius' Meditations), then early modern (Descartes, Hume), then ethics (Mill, Kant, Singer)
- read texts as arguments, not conclusions; use the Stanford Encyclopedia of Philosophy for unclear terms; most books are free on Project Gutenberg

**Fields:**
- `topic`: foundational philosophy reading list
- `concepts_list`: ancient philosophy, early modern philosophy, ethics, what knowledge is, is something good because the gods command it, problem of induction, utilitarianism, intentions versus consequences, reading arguments critically
- `definitions_list`: ancient philosophy: foundational systems of thought in Greece, India and China from about the 6th century BCE to the fall of the Roman Empire, early modern philosophy (16th-18th centuries): a shift from medieval scholasticism toward reason, science and individualism, ethics: the branch of philosophy that studies right and wrong, good and bad, and moral duty
- `examples_list`: []
- `resources_list`: Plato, Meno, Plato, Euthyphro, Marcus Aurelius, Meditations, Descartes, Meditations on First Philosophy, Hume, An Enquiry Concerning Human Understanding, Mill, Utilitarianism, Kant, Groundwork of the Metaphysics of Morals, Peter Singer, Famine, Affluence and Morality, Philosophize This! podcast, Stanford Encyclopedia of Philosophy, Project Gutenberg

**Evidence:** `topic` spoken "learn foundational philosophy"; `resources_list` visible_text "MENO"; `definitions_list` visible_text "Ancient philosophy refers to the foundational systems of thought"; `concepts_list` spoken "to ask what knowledge actually is"

**Check:** Definitions come from on-screen web snippets shown as overlays (not spoken). Week 4 is unclear: around 1:39 she says 'Speaking of criticisms', so Singer may be week 4: check. examples_list left empty; the Euthyphro question could count as an example. Long list: expect partial recall.

## ext_dev_08 · m_035 · learning
**Title:** Harness Engineering: Anatomy, Architecture, and Evolution of Coding Agents

**Summary points:**
- a source-code study of 11 production coding-agent harnesses, plus Omnigent as a meta-harness
- none of the 11 imports an agent framework or retrieves code with embeddings
- yields 13 observations, 29 design patterns, 18 recommendations and a 90-line scaffold

**Fields:**
- `topic`: harness engineering for coding agents
- `concepts_list`: agent is a model plus a harness, harness subsystems: loop, tools, context, safety, orchestration, extensions, LLM integration, meta-harness, SKILL.md skills, MCP, ACP, deterministic retrieval with ripgrep, tree-sitter and glob, convergence becomes imitation
- `definitions_list`: agent: a model plus a harness, harness: the runtime that couples an LLM to the world through a loop, tools, context management, safety controls, orchestration and extension surfaces
- `examples_list`: Claude Code, Codex CLI, Gemini CLI, Mistral Vibe, OpenHands, Aider, Mini-SWE-Agent, Hermes, Pi, OpenCode, OpenClaw, Omnigent
- `resources_list`: arXiv:2609.00006

**Evidence:** `topic` visible_text "Harness Engineering"; `definitions_list` visible_text "An agent is a model plus a harness"; `examples_list` visible_text "Claude Code (Anthropic), Codex CLI (OpenAI)"; `resources_list` visible_text "arXiv:2609.00006v1"

**Check:** Messy case: dense small text. Authors (Barbaste, Darrigol, Vu, Wiltberger) and date (July 2026) could go in resources_list: decide. m_066 is a byte-identical copy and should be rejected at upload, not extracted.

## ext_dev_09 · m_036 · other
**Title:** Our Perfect Storm book review

**Summary points:**
- review of Our Perfect Storm by Carley Fortune, rated 5 stars, 2 spice, 3 brain
- standalone friends-to-lovers romance
- Frankie, left on her wedding day, goes on her honeymoon to Tofino with best friend George

**Fields:**
- `subject`: Our Perfect Storm by Carley Fortune (book review)
- `facts_list`: rated 5 stars, 2 spice and 3 brain, standalone romance, lifelong best friends to lovers, Frankie is left on her wedding day and two months later George makes her go on her honeymoon to Tofino, the reviewer's favourite Carley Fortune book, themes: letter writing, forced proximity, healing
- `actions_list`: []
- `entities_list`: Our Perfect Storm, Carley Fortune, Frankie, George, Tofino, @gabikozreads

**Evidence:** `subject` visible_text "Our Perfect Storm"; `facts_list` visible_text "Lifelong Best Friends to Lovers"; `entities_list` visible_text "CARLEY FORTUNE"

**Check:** Ratings use emoji (star, chili, brain): check the app reads '2 spice' and '3 brain' correctly. No actions are given: actions_list [] tests the null rule.

## ext_dev_10 · m_012 · travel
**Title:** Northeast India: Tawang to Kaziranga

**Summary points:**
- a group trip to Northeast India beyond Meghalaya
- Tawang in Arunachal Pradesh: snow peaks, Sangti Valley, Jung Waterfalls and Bum La Pass at the border
- a national park in Assam with one-horned rhinoceros

**Fields:**
- `destination`: Northeast India (Arunachal Pradesh and Assam)
- `places_list`: tawang, sangti valley, jung waterfalls, bum la pass, kaziranga national park
- `activities_list`: watching sunrise and sunset over the himalayas, jungle safari, seeing one-horned rhinoceros
- `transport`: null
- `cost`: null
- `best_time`: null

**Evidence:** `destination` visible_text "Northeast isn't just about Meghalaya"; `places_list` visible_text "First stop Tawang (Arunachal Pradesh)"; `activities_list` visible_text "One horn Rhinoceros"

**Check:** Messy case: stylised, fading text. The park name is cut off on screen ('...tional Park (Assam)'): I assumed Kaziranga, check the audio. A plane, a jeep and a bus with a permit appear only visually, so transport is null unless spoken. It is an ad for an Exoticamp group trip (exoticamp.com): add as entity? Not a field in travel.
