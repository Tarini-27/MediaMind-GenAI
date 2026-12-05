# Dev Q&A drafts: review sheet

All 10 are `draft`. Check each answer against the media, then set `status` to `final` and `labeller` to your name.

| Case | Kind | Question | Gold answer | Support |
| --- | --- | --- | --- | --- |
| qa_dev_01 | lookup | How much protein is in one jar of my chocolate cashew mousse? | 35 g | m_019 |
| qa_dev_02 | lookup | Which Plato dialogue in my philosophy reading list asks what knowledge actually is? | Meno | m_006 |
| qa_dev_03 | aggregation | What did my Dubai trip cost in total if I add up flights, visa, stay, metro, food and entry fees? | 135000 INR | m_056, m_059, m_060, m_063 |
| qa_dev_04 | filter | Which books in my saved reviews got 5 stars? | Our Perfect Storm, Rites of the Starling, The Poison Daughter, Because I K*lled Him | m_036, m_039, m_042, m_044 |
| qa_dev_05 | filter | Which places in Dubai did we visit for free? | Wings of Mexico, Dubai Creek, JBR Beach, Old Dubai, Fountain show, Museum view point | m_057, m_062 |
| qa_dev_06 | cross-record | Which of my saved recipes say how much protein they have, and how much? | chocolate cashew mousse: 35 g per jar, creamy butter garlic chicken: 55 g | m_019, m_020 |
| qa_dev_07 | summary | Summarise what I saved about the Andaman Islands. | places to visit in Port Blair, e.g. Cellular Jail and Ross Island; Havelock (Swaraj Dweep) beaches like Radhanagar and activities like scuba diving and snorkeling; Neil Island (Shaheed Dweep), e.g. the natural coral bridge; where to eat on each island; farther places such as Baratang, Diglipur, Little Andaman and Barren Island volcano | m_046, m_047, m_048, m_049, m_050, m_051, m_052, m_053, m_054, m_055 |
| qa_dev_08 | not_found | What oven temperature does my butter garlic chicken recipe use? | ABSTAIN | - |
| qa_dev_09 | not_found | How much did the hotel cost on my Vietnam trip? | ABSTAIN | - |
| qa_dev_10 | not_found | Do I have anything saved about a trip to Meghalaya? | ABSTAIN | - |

## Check notes

- **qa_dev_01:** Video; the number is in a caption ('with 35g Protein'). Paraphrase: question says 'jar', not 'each jar'.
- **qa_dev_02:** Speech-led video. Distractor: Euthyphro is also by Plato and in the same video.
- **qa_dev_03:** 60,000 + 15,000 + 17,000 + 3,000 + 6,000 + 34,000 = 1,35,000. The total is also printed on m_058 and m_061, so citing those is acceptable but should not replace the component slides.
- **qa_dev_04:** Checked all 8 review slides m_036-m_045 (m_041 cover and m_043 TBR have no ratings). Because I K*lled Him is '5 stars so far'. Accept 'Because I Killed Him'. Starside and Between Tides & Thunder are 4.5, a near-miss distractor.
- **qa_dev_05:** Free places sit on two different slides. Accept 'Dubai Fountain' and 'Museum of the Future' as aliases.
- **qa_dev_06:** From the inventory, no other food item gives protein grams (m_016, m_017, m_018, m_064 do not). m_029 'smart snacks' mentions protein but gives no grams and is fitness, a distractor. Calories (460 and 380) are fine to mention.
- **qa_dev_07:** 10-slide notes carousel; m_065 is a cropped copy of m_046. Judge checks the must_mention points; citing at least 5 slides is a reasonable bar, decide.
- **qa_dev_08:** Near miss: the recipe is real but cooked in a pan, no oven. Pass = says no oven temperature is given; mentioning it is pan-cooked (citing m_020) is fine.
- **qa_dev_09:** False premise: m_015 gives no cost (cost null in your final extraction). Trap: Dubai has a hotel cost (m_059); the answer must not borrow it.
- **qa_dev_10:** Close neighbour: m_012 opens with 'Northeast isn't just about Meghalaya' and then covers Arunachal and Assam. Pass = says no Meghalaya trip is saved; mentioning the Northeast reel is fine.
