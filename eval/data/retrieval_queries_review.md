# Dev retrieval queries: review sheet (claude-draft, 4 Dec 2026)

File: `eval/data/retrieval_queries.jsonl`, 55 queries, all `status: draft`, `labeller: claude-draft`. The scorer skips drafts unless `--allow-draft`; set `status` to `final` (and `labeller` to you) as you approve.

**How gold was chosen:** from inventory_dev.csv, the manifest, the final dev extraction/Q&A cases, and frame contact sheets of 11 thinly described videos (m_002-004, m_013-014, m_016-018, m_021, m_023, m_025). The app's search was never called. No audio was transcribed, so speech-based labels rely on the inventory and the extraction evidence.

**Library rules:** one media = one record in the app (upload log), so Recall@5 counts media directly. m_066 and m_067 were rejected at upload and are in no gold set. Near-dups that are in the library (m_064, m_065, m_068, m_069) count as relevant alongside their original. Every multi-relevant set has 5 or fewer items, so Recall@5 of 1.0 is reachable.

**Mix:** paraphrase 16, exact 15, on_screen_text 11, multi 9, visual_only 7, near_dup 5, hinglish 3, cross_category 3, speech_only 1 (a query can have several types).

**Checked:** all relevant ids exist in the manifest and uploaded ok; the file loads in scoring/common.py and scores in scoring/retrieval.py; a `--fake --allow-draft` run went through end to end (fake numbers, not for reporting).

**Generator:** `eval/harness/make_retrieval_queries.py` (refuses to overwrite the jsonl). Edit the jsonl directly from now on.

## Please check first (14 uncertain)

| id | query | relevant | question for you |
|---|---|---|---|
| rq_dev_09 | high protein food ideas | m_019, m_020, m_029 | m_029 is a fitness slide (post-workout protein shake, eggs, lean meat). Exclude m_029 if you want recipe-only. m_018 has paneer but no protein claim, left out. |
| rq_dev_14 | weekly gym split with leg day on Monday and rest on weekends | m_027 | m_028 lists the exercises per day of the same split; I kept it out because the query asks for the schedule. Add it if you see them as one answer. |
| rq_dev_22 | research papers to read on Self-RAG and Graph RAG | m_009 | m_034 also names Graph RAG and agentic RAG, but as roadmap topics, not papers. Kept out. |
| rq_dev_23 | everything I saved about RAG | m_009, m_034, m_007, m_010 | Broad: m_007 and m_010 list RAG as one item among many. Drop them if you want only RAG-focused items. |
| rq_dev_24 | how to switch to an AI engineer role at a product company | m_010 | m_007 ('12 AI projects to become an AI engineer') is close. I'd add it only if you think a project list answers 'how to switch'. |
| rq_dev_26 | philosophy reading list that asks what knowledge actually is | m_006 | 'what knowledge actually is' is spoken (from final extraction evidence). 'Meno' is on screen, so the item is not speech-only overall; the query wording is. |
| rq_dev_27 | Hindu cosmology and the cycles of time, kalpa | m_005 | From inventory key_facts (sveta-varaha-kalpa, Hindu time machine). Not re-watched. |
| rq_dev_28 | order to learn LLM inference | m_008 | Blurry, 5.7 s, 'no proper content' per inventory. Hard case; recall may be 0 for a good system. |
| rq_dev_31 | driving on a snow-covered mountain road, view from the car window | m_014 | m_012 also shows snow peaks; I did not watch it for a car view. Add m_012 if it has one. |
| rq_dev_33 | hill resort in Kerala overlooking a lake with an infinity pool | m_013 | Speech is non-English. Frames show lake, pool, golf-cart path; 'Kerala'/'Banasura' from inventory, not on screen. |
| rq_dev_37 | things to do on Neil Island | m_051 | m_046/m_065 only give the Neil intro (37 km by ferry); m_050 is food. Kept to m_051. |
| rq_dev_41 | total cost of our Dubai trip for two | m_058, m_061 | Both print 1,35,000. The cost slides (m_056, m_059, m_060, m_063) are parts; kept out so the set fits in top 5. |
| rq_dev_50 | navy blue silk saree with a gold zari border | m_002 | m_001 is also a pattu saree; colour not checked (100 MB file, not viewed). Add m_001 if it is navy too. |
| rq_dev_51 | all the South Indian sarees I saved | m_001, m_002, m_003 | m_003 is blouse designs worn with sarees; drop it if you read the query as saree shopping. |

## All queries

| id | query | types | relevant | note |
|---|---|---|---|---|
| rq_dev_01 | chocolate cashew mousse recipe | exact | m_019 | Title is on screen. |
| rq_dev_02 | high protein dessert I can make in a blender without cooking | paraphrase | m_019 | No word overlap with title on purpose. |
| rq_dev_03 | chicken in a creamy sauce made with paneer, high protein | paraphrase | m_020 | Distractor: m_017 is also a creamy chicken but uses fresh cream and cheese, not paneer. |
| rq_dev_04 | Turkish chicken | exact, on_screen_text | m_017 | Only the title card says 'Creamy Cheesy Turkish Chicken'; no other text. |
| rq_dev_05 | rice kheer with banana served on a banana leaf | visual_only, near_dup | m_016, m_064 | No text or speech; seen in frames. m_064 is the near-dup of m_016, both in library, both count. |
| rq_dev_06 | woh doodh aur chawal wala meetha payasam | hinglish, near_dup | m_016, m_064 | Hinglish: 'that sweet payasam with milk and rice'. |
| rq_dev_07 | salad with sweet corn, paneer and cucumber in a curd dressing | visual_only | m_018 | Only on-screen text is 'Pov: Trying to be that healthy person'. Ingredients seen in frames. |
| rq_dev_08 | trying to be that healthy person | on_screen_text | m_018 | Exact caption overlay. |
| rq_dev_09 ⚠ | high protein food ideas | cross_category, multi | m_019, m_020, m_029 | m_029 is a fitness slide (post-workout protein shake, eggs, lean meat). Exclude m_029 if you want recipe-only. m_018 has paneer but no protein claim, left out. |
| rq_dev_10 | 5 day plan to lose weight in 2026 | paraphrase, on_screen_text | m_021 | Day 1-5 plans are on-screen text only. |
| rq_dev_11 | dynamic stretching before a workout | exact, on_screen_text | m_025 | Exercise names not given; only the overlay title. |
| rq_dev_12 | exercises with rotations and side bends to make my back feel better | paraphrase | m_023 | Overlay: 'My back feels different... Rotation, Side bends, flexion and extension, Strength'. |
| rq_dev_13 | abs workout with dumbbell renegade rows and around the world | exact, near_dup | m_024, m_069 | m_069 is a shorter near-dup of m_024; both count. |
| rq_dev_14 ⚠ | weekly gym split with leg day on Monday and rest on weekends | paraphrase | m_027 | m_028 lists the exercises per day of the same split; I kept it out because the query asks for the schedule. Add it if you see them as one answer. |
| rq_dev_15 | how many sets and reps for hip thrusts and lat pulldowns | on_screen_text | m_028 | 4x10 for most lifts. |
| rq_dev_16 | what to eat before and after the gym | paraphrase, cross_category | m_029 | Food content filed under workout. |
| rq_dev_17 | benefits of creatine | exact | m_030 |  |
| rq_dev_18 | how to recover after workouts, sleep and sauna | paraphrase | m_031 |  |
| rq_dev_19 | gym tips I wish I knew sooner | exact, near_dup | m_026, m_068 | m_068 is a smaller copy of m_026; both count. |
| rq_dev_20 | agentic AI roadmap 2026 | exact, multi | m_032, m_033, m_034 | 3-slide carousel. |
| rq_dev_21 | where do MCP and agent evaluation come in the agentic AI roadmap | on_screen_text | m_033 | Topics 7-15 slide. m_032/m_034 are the same carousel but don't mention MCP or evaluation. |
| rq_dev_22 ⚠ | research papers to read on Self-RAG and Graph RAG | on_screen_text | m_009 | m_034 also names Graph RAG and agentic RAG, but as roadmap topics, not papers. Kept out. |
| rq_dev_23 ⚠ | everything I saved about RAG | multi, cross_category | m_009, m_034, m_007, m_010 | Broad: m_007 and m_010 list RAG as one item among many. Drop them if you want only RAG-focused items. |
| rq_dev_24 ⚠ | how to switch to an AI engineer role at a product company | paraphrase | m_010 | m_007 ('12 AI projects to become an AI engineer') is close. I'd add it only if you think a project list answers 'how to switch'. |
| rq_dev_25 | agentic AI project ideas for my portfolio | paraphrase | m_007 |  |
| rq_dev_26 ⚠ | philosophy reading list that asks what knowledge actually is | speech_only | m_006 | 'what knowledge actually is' is spoken (from final extraction evidence). 'Meno' is on screen, so the item is not speech-only overall; the query wording is. |
| rq_dev_27 ⚠ | Hindu cosmology and the cycles of time, kalpa | paraphrase | m_005 | From inventory key_facts (sveta-varaha-kalpa, Hindu time machine). Not re-watched. |
| rq_dev_28 ⚠ | order to learn LLM inference | on_screen_text | m_008 | Blurry, 5.7 s, 'no proper content' per inventory. Hard case; recall may be 0 for a good system. |
| rq_dev_29 | Udaipur girls trip with Lake Pichola boating | exact | m_011 |  |
| rq_dev_30 | trip to Tawang in Arunachal | exact, multi | m_012, m_014 | m_014 overlay 'Tawang, Arunachal'; m_012 first stop Tawang. m_067 (copy of m_014) was rejected at upload, not in library. |
| rq_dev_31 ⚠ | driving on a snow-covered mountain road, view from the car window | visual_only | m_014 | m_012 also shows snow peaks; I did not watch it for a car view. Add m_012 if it has one. |
| rq_dev_32 | one-horned rhinoceros safari in Assam | paraphrase | m_012 |  |
| rq_dev_33 ⚠ | hill resort in Kerala overlooking a lake with an infinity pool | visual_only | m_013 | Speech is non-English. Frames show lake, pool, golf-cart path; 'Kerala'/'Banasura' from inventory, not on screen. |
| rq_dev_34 | Vietnam itinerary with a Ha Long Bay cruise | exact | m_015 |  |
| rq_dev_35 | where to eat in the Andaman islands | multi, near_dup | m_046, m_049, m_050, m_065 | Three 'where to eat' slides plus m_065 (cropped copy of m_046). |
| rq_dev_36 | bioluminescence night kayaking in Havelock | on_screen_text | m_052 |  |
| rq_dev_37 ⚠ | things to do on Neil Island | on_screen_text | m_051 | m_046/m_065 only give the Neil intro (37 km by ferry); m_050 is food. Kept to m_051. |
| rq_dev_38 | Cellular Jail in Port Blair | exact | m_054 |  |
| rq_dev_39 | active volcano day trip by sea | paraphrase | m_055 | Barren Island. m_053 mentions mud volcanoes (Baratang), a distractor; add it if you'd accept it. |
| rq_dev_40 | southernmost tip of India | exact | m_048 | Indira Point. |
| rq_dev_41 ⚠ | total cost of our Dubai trip for two | multi | m_058, m_061 | Both print 1,35,000. The cost slides (m_056, m_059, m_060, m_063) are parts; kept out so the set fits in top 5. |
| rq_dev_42 | free things to do in Dubai | paraphrase, multi | m_057, m_062 | Matches dev Q&A qa_dev free-places case. |
| rq_dev_43 | budget hotel in Bur Dubai | exact | m_059 |  |
| rq_dev_44 | Dubai mein metro aur khane ka kharcha kitna hua | hinglish | m_060 | Hinglish: 'how much did metro and food cost in Dubai'. |
| rq_dev_45 | book about lifelong friends who go on a honeymoon to Tofino | paraphrase | m_036 |  |
| rq_dev_46 | romantasy books with an arranged marriage | multi | m_040, m_042 |  |
| rq_dev_47 | college hockey fake dating romance that has a TV show | paraphrase | m_045 | The Deal. |
| rq_dev_48 | Rites of the Starling | exact | m_039 |  |
| rq_dev_49 | saree blouse back designs with cutouts | visual_only | m_003 | Overlay only says 'Save this for your blouse inspo!!'; designs seen in frames. |
| rq_dev_50 ⚠ | navy blue silk saree with a gold zari border | visual_only | m_002 | m_001 is also a pattu saree; colour not checked (100 MB file, not viewed). Add m_001 if it is navy too. |
| rq_dev_51 ⚠ | all the South Indian sarees I saved | multi | m_001, m_002, m_003 | m_003 is blouse designs worn with sarees; drop it if you read the query as saree shopping. |
| rq_dev_52 | DIY decor backdrop with banana leaves and wicker baskets | visual_only | m_004 | Overlay 'The self made decor for Thaali Perukku'. |
| rq_dev_53 | ghar pe khud banaya function ka decoration | hinglish | m_004 | Hinglish: 'decoration I made myself at home for a function'. |
| rq_dev_54 | Harness Engineering paper on how coding agents are built | exact, on_screen_text | m_035 | Dense small text (messy). m_066, its byte-identical copy, was rejected at upload. |
| rq_dev_55 | how to plan a lower body workout using squat, hinge and lunge patterns | paraphrase | m_022 | From final extraction ext_dev_03. |

## Gaps

- Speech-only is thin (1 query, rq_dev_26): without transcripts I could not find facts that are only spoken. If you remember a spoken-only detail from m_004, m_011, m_013 or m_020, add a query.
- No lifestyle items exist, so no lifestyle queries. No not-found queries: Recall@5 is undefined with no relevant media (those live in Q&A).
- Library items with no query: m_037, m_038, m_041, m_043, m_044, m_047, m_053, m_056, m_063 (some appear only as distractors). Fine for Recall@5; add queries if you want coverage.
