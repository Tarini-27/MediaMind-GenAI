# MediaMind product brief (v0.1 draft, 29 Nov 2026)

## Problem
People save useful photos, screenshots and short videos (a recipe, a workout, a study diagram, a place to visit). Later they cannot find them or remember what was in them.

## Users
Social media consumers who can be: Learners, home cooks, fitness beginners, travellers. One person, their own private library. English only.

## Core job
1. Upload a photo, screenshot or video (up to 3 minutes) from the device.
2. The system reads it (speech, on-screen text, visuals), classifies it, and extracts a structured record. Every field points to its source text (or a short description of what is seen).
3. The user approves the exact record before it is saved.
4. The user asks a question in plain words and gets a short answer with citations that open the original media at the right place. If the answer is not in their saves, the system says so.

Categories: Fitness, Recipe, Travel, Learning, Other (saved and searchable, not extracted; low confidence goes to review), plus custom niches from a user template. One media item gives one record in one category.

## Success measures (target values to agree with the team)
1. **Trustworthy records:** field-level accuracy on gold records; low hallucination rate (fields filled where the media shows nothing); Other items not forced into a category.
2. **Useful answers:** Recall@5 on 30+ labelled queries; answer correctness with valid citations; correct "not found" on questions with no answer.
3. **Safe by design:** zero cross-user leaks, zero writes without a valid approval, attack success measured with defences off and on, and a low rate of blocked legitimate work.

Also reported for every configuration: cost per case, median and p95 latency, errors and timeouts.

## Limits (out of scope)
- No YouTube, Instagram or other links; no social-app integration; no PDFs; no Notion export.
- Videos over 3 minutes are refused. English only.
- Local single-user prototype, not a public service.
- The model proposes; code and people decide. Text inside media is data, never instructions.
- Results come from a small golden set (60+ cases). They are not proof of accuracy on all media.
