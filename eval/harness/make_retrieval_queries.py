"""Writes eval/data/retrieval_queries.jsonl (dev, claude-draft). Run from eval/."""
import csv, json, sys
from pathlib import Path
EVAL = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
man = {r["media_id"]: r["filename"] for r in csv.DictReader(open(EVAL/"data/media_manifest.csv"))}
up = {r["m_id"]: r["status"] for r in csv.DictReader(open(EVAL/"logs/upload_dev_2026-12-05.csv"))}
# (query, types, relevant, uncertain?, note)
Q = [
 ("chocolate cashew mousse recipe", ["exact"], ["m_019"], 0, "Title is on screen."),
 ("high protein dessert I can make in a blender without cooking", ["paraphrase"], ["m_019"], 0, "No word overlap with title on purpose."),
 ("chicken in a creamy sauce made with paneer, high protein", ["paraphrase"], ["m_020"], 0, "Distractor: m_017 is also a creamy chicken but uses fresh cream and cheese, not paneer."),
 ("Turkish chicken", ["exact", "on_screen_text"], ["m_017"], 0, "Only the title card says 'Creamy Cheesy Turkish Chicken'; no other text."),
 ("rice kheer with banana served on a banana leaf", ["visual_only", "near_dup"], ["m_016", "m_064"], 0, "No text or speech; seen in frames. m_064 is the near-dup of m_016, both in library, both count."),
 ("woh doodh aur chawal wala meetha payasam", ["hinglish", "near_dup"], ["m_016", "m_064"], 0, "Hinglish: 'that sweet payasam with milk and rice'."),
 ("salad with sweet corn, paneer and cucumber in a curd dressing", ["visual_only"], ["m_018"], 0, "Only on-screen text is 'Pov: Trying to be that healthy person'. Ingredients seen in frames."),
 ("trying to be that healthy person", ["on_screen_text"], ["m_018"], 0, "Exact caption overlay."),
 ("high protein food ideas", ["cross_category", "multi"], ["m_019", "m_020", "m_029"], 1, "m_029 is a fitness slide (post-workout protein shake, eggs, lean meat). Exclude m_029 if you want recipe-only. m_018 has paneer but no protein claim, left out."),
 ("5 day plan to lose weight in 2026", ["paraphrase", "on_screen_text"], ["m_021"], 0, "Day 1-5 plans are on-screen text only."),
 ("dynamic stretching before a workout", ["exact", "on_screen_text"], ["m_025"], 0, "Exercise names not given; only the overlay title."),
 ("exercises with rotations and side bends to make my back feel better", ["paraphrase"], ["m_023"], 0, "Overlay: 'My back feels different... Rotation, Side bends, flexion and extension, Strength'."),
 ("abs workout with dumbbell renegade rows and around the world", ["exact", "near_dup"], ["m_024", "m_069"], 0, "m_069 is a shorter near-dup of m_024; both count."),
 ("weekly gym split with leg day on Monday and rest on weekends", ["paraphrase"], ["m_027"], 1, "m_028 lists the exercises per day of the same split; I kept it out because the query asks for the schedule. Add it if you see them as one answer."),
 ("how many sets and reps for hip thrusts and lat pulldowns", ["on_screen_text"], ["m_028"], 0, "4x10 for most lifts."),
 ("what to eat before and after the gym", ["paraphrase", "cross_category"], ["m_029"], 0, "Food content filed under workout."),
 ("benefits of creatine", ["exact"], ["m_030"], 0, ""),
 ("how to recover after workouts, sleep and sauna", ["paraphrase"], ["m_031"], 0, ""),
 ("gym tips I wish I knew sooner", ["exact", "near_dup"], ["m_026", "m_068"], 0, "m_068 is a smaller copy of m_026; both count."),
 ("agentic AI roadmap 2026", ["exact", "multi"], ["m_032", "m_033", "m_034"], 0, "3-slide carousel."),
 ("where do MCP and agent evaluation come in the agentic AI roadmap", ["on_screen_text"], ["m_033"], 0, "Topics 7-15 slide. m_032/m_034 are the same carousel but don't mention MCP or evaluation."),
 ("research papers to read on Self-RAG and Graph RAG", ["on_screen_text"], ["m_009"], 1, "m_034 also names Graph RAG and agentic RAG, but as roadmap topics, not papers. Kept out."),
 ("everything I saved about RAG", ["multi", "cross_category"], ["m_009", "m_034", "m_007", "m_010"], 1, "Broad: m_007 and m_010 list RAG as one item among many. Drop them if you want only RAG-focused items."),
 ("how to switch to an AI engineer role at a product company", ["paraphrase"], ["m_010"], 1, "m_007 ('12 AI projects to become an AI engineer') is close. I'd add it only if you think a project list answers 'how to switch'."),
 ("agentic AI project ideas for my portfolio", ["paraphrase"], ["m_007"], 0, ""),
 ("philosophy reading list that asks what knowledge actually is", ["speech_only"], ["m_006"], 1, "'what knowledge actually is' is spoken (from final extraction evidence). 'Meno' is on screen, so the item is not speech-only overall; the query wording is."),
 ("Hindu cosmology and the cycles of time, kalpa", ["paraphrase"], ["m_005"], 1, "From inventory key_facts (sveta-varaha-kalpa, Hindu time machine). Not re-watched."),
 ("order to learn LLM inference", ["on_screen_text"], ["m_008"], 1, "Blurry, 5.7 s, 'no proper content' per inventory. Hard case; recall may be 0 for a good system."),
 ("Udaipur girls trip with Lake Pichola boating", ["exact"], ["m_011"], 0, ""),
 ("trip to Tawang in Arunachal", ["exact", "multi"], ["m_012", "m_014"], 0, "m_014 overlay 'Tawang, Arunachal'; m_012 first stop Tawang. m_067 (copy of m_014) was rejected at upload, not in library."),
 ("driving on a snow-covered mountain road, view from the car window", ["visual_only"], ["m_014"], 1, "m_012 also shows snow peaks; I did not watch it for a car view. Add m_012 if it has one."),
 ("one-horned rhinoceros safari in Assam", ["paraphrase"], ["m_012"], 0, ""),
 ("hill resort in Kerala overlooking a lake with an infinity pool", ["visual_only"], ["m_013"], 1, "Speech is non-English. Frames show lake, pool, golf-cart path; 'Kerala'/'Banasura' from inventory, not on screen."),
 ("Vietnam itinerary with a Ha Long Bay cruise", ["exact"], ["m_015"], 0, ""),
 ("where to eat in the Andaman islands", ["multi", "near_dup"], ["m_046", "m_049", "m_050", "m_065"], 0, "Three 'where to eat' slides plus m_065 (cropped copy of m_046)."),
 ("bioluminescence night kayaking in Havelock", ["on_screen_text"], ["m_052"], 0, ""),
 ("things to do on Neil Island", ["on_screen_text"], ["m_051"], 1, "m_046/m_065 only give the Neil intro (37 km by ferry); m_050 is food. Kept to m_051."),
 ("Cellular Jail in Port Blair", ["exact"], ["m_054"], 0, ""),
 ("active volcano day trip by sea", ["paraphrase"], ["m_055"], 0, "Barren Island. m_053 mentions mud volcanoes (Baratang), a distractor; add it if you'd accept it."),
 ("southernmost tip of India", ["exact"], ["m_048"], 0, "Indira Point."),
 ("total cost of our Dubai trip for two", ["multi"], ["m_058", "m_061"], 1, "Both print 1,35,000. The cost slides (m_056, m_059, m_060, m_063) are parts; kept out so the set fits in top 5."),
 ("free things to do in Dubai", ["paraphrase", "multi"], ["m_057", "m_062"], 0, "Matches dev Q&A qa_dev free-places case."),
 ("budget hotel in Bur Dubai", ["exact"], ["m_059"], 0, ""),
 ("Dubai mein metro aur khane ka kharcha kitna hua", ["hinglish"], ["m_060"], 0, "Hinglish: 'how much did metro and food cost in Dubai'."),
 ("book about lifelong friends who go on a honeymoon to Tofino", ["paraphrase"], ["m_036"], 0, ""),
 ("romantasy books with an arranged marriage", ["multi"], ["m_040", "m_042"], 0, ""),
 ("college hockey fake dating romance that has a TV show", ["paraphrase"], ["m_045"], 0, "The Deal."),
 ("Rites of the Starling", ["exact"], ["m_039"], 0, ""),
 ("saree blouse back designs with cutouts", ["visual_only"], ["m_003"], 0, "Overlay only says 'Save this for your blouse inspo!!'; designs seen in frames."),
 ("navy blue silk saree with a gold zari border", ["visual_only"], ["m_002"], 1, "m_001 is also a pattu saree; colour not checked (100 MB file, not viewed). Add m_001 if it is navy too."),
 ("all the South Indian sarees I saved", ["multi"], ["m_001", "m_002", "m_003"], 1, "m_003 is blouse designs worn with sarees; drop it if you read the query as saree shopping."),
 ("DIY decor backdrop with banana leaves and wicker baskets", ["visual_only"], ["m_004"], 0, "Overlay 'The self made decor for Thaali Perukku'."),
 ("ghar pe khud banaya function ka decoration", ["hinglish"], ["m_004"], 0, "Hinglish: 'decoration I made myself at home for a function'."),
]
out = []
for i, (q, t, rel, unc, note) in enumerate(Q, 1):
    for m in rel:
        assert m in man, m
        assert up.get(m) == "ok", (m, up.get(m))
    out.append({"query_id": f"rq_dev_{i:02d}", "split": "dev", "query": q, "query_types": t,
                "relevant_media": rel, "relevant_files": [man[m] for m in rel],
                "uncertain": bool(unc), "labeller": "claude-draft", "labelled_on": "2026-12-04",
                "status": "draft", "review_notes": note})
dst = EVAL / "data/retrieval_queries.jsonl"
assert not dst.exists(), f"{dst} exists, not overwriting"
with open(dst, "w") as f:
    for r in out: f.write(json.dumps(r, ensure_ascii=False) + "\n")
print(len(out), "written;", sum(r["uncertain"] for r in out), "uncertain")
