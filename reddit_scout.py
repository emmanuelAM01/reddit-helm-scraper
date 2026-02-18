import os
import re
import time
from datetime import datetime, timezone, timedelta
import pandas as pd
import praw
from dotenv import load_dotenv

load_dotenv()

CLIENT_ID = os.getenv("REDDIT_CLIENT_ID")
CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET")
USER_AGENT = os.getenv("REDDIT_USER_AGENT")

if not (CLIENT_ID and CLIENT_SECRET and USER_AGENT):
    raise SystemExit("you gotta set the .env")

SUBREDDITS = [
    "smallbusiness",
    "Entrepreneur",
    "startups",
    "consulting",
    "freelance",
    "ChatGPT",
    "NoCode",
]

STRONG = [
    r"\b(i don’t understand|i don't understand)\b.*\b(ai|chatgpt)\b",
    r"\bhow do i\b.*\b(chatgpt|ai)\b.*\b(for my business|in my business)\b",
    r"\bfeel behind\b.*\b(ai|chatgpt)\b",
    r"\bwhere do i start\b.*\b(ai|chatgpt)\b",
    r"\b(help|advice)\b.*\b(ai|chatgpt)\b.*\b(business|company|team)\b",
]

WEAK = [
    r"\bautomate\b.*\b(business|workflow|process|admin|ops)\b",
    r"\bcrm\b|\binvoic(e|ing)\b|\bscheduling\b|\bcustomer support\b",
    r"\bops\b|\boperations\b|\bprocess(es)?\b",
    r"\bsmall business\b|\bmy business\b|\bclient(s)?\b",
]

STRONG_RE = [re.compile(p, re.IGNORECASE) for p in STRONG]
WEAK_RE = [re.compile(p, re.IGNORECASE) for p in WEAK]

LOOKBACK_HOURS = 72
MAX_POSTS_PER_SUB = 150

def score_text(text: str):
    matches = []
    score = 0
    for rx in STRONG_RE:
        if rx.search(text):
            score += 2
            matches.append(rx.pattern)
    for rx in WEAK_RE:
        if rx.search(text):
            score += 1
            matches.append(rx.pattern)
    return score, matches

def main():
    reddit = praw.Reddit(
        client_id=CLIENT_ID,
        client_secret=CLIENT_SECRET,
        user_agent=USER_AGENT,
        check_for_async=False,
    )

    cutoff = datetime.now(timezone.utc) - timedelta(hours=LOOKBACK_HOURS)
    rows = []

    for sub in SUBREDDITS:
        subreddit = reddit.subreddit(sub)
        count = 0
        for post in subreddit.new(limit=MAX_POSTS_PER_SUB):
            created = datetime.fromtimestamp(post.created_utc, tz=timezone.utc)
            if created < cutoff:
                break

            text = f"{post.title}\n{post.selftext or ''}"
            s, m = score_text(text)
            if s >= 3:
                rows.append({
                    "subreddit": sub,
                    "title": post.title[:300],
                    "url": f"https://www.reddit.com{post.permalink}",
                    "author": str(post.author) if post.author else "",
                    "created_utc": created.isoformat(),
                    "score": s,
                    "num_comments": post.num_comments,
                    "upvotes": getattr(post, "score", 0),
                    "matches": ";".join(m)[:1000],
                })

            count += 1

        # small delay between subs
        time.sleep(1)

    df = pd.DataFrame(rows).sort_values(["score", "created_utc"], ascending=[False, False])
    out = "reddit_leads.csv"
    df.to_csv(out, index=False)

if __name__ == "__main__":
    main()
