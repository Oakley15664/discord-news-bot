"""
每日早上 7:00 (台灣時間 UTC+8) 自動發送 AI 整理新聞到 Discord
需要: pip install discord.py google-generativeai httpx python-dotenv duckduckgo-search
"""

import discord
import google.generativeai as genai
import asyncio
import os
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from duckduckgo_search import DDGS

load_dotenv()

DISCORD_TOKEN   = os.getenv("DISCORD_TOKEN")
CHANNEL_ID      = int(os.getenv("DISCORD_CHANNEL_ID"))
GEMINI_API_KEY  = os.getenv("GEMINI_API_KEY")

genai.configure(api_key=GEMINI_API_KEY)

SEARCH_QUERIES = [
      "Multi-Agent LLM RAG 2026",
      "LangGraph AutoGen news 2026",
      "LLM hallucination reduction agent",
      "virtual tour guide AI system",
]

TAIPEI_TZ = timezone(timedelta(hours=8))

def fetch_news(query: str) -> list:
      results = []
      try:
                with DDGS() as ddgs:
                              for r in ddgs.news(query, max_results=3):
                                                results.append({
                                                                      "title": r.get("title", "")[:120],
                                                                      "url":   r.get("url", ""),
                                                                      "body":  r.get("body", "")[:200],
                                                })
      except Exception as e:
                print(f"搜尋失敗 [{query}]: {e}")
            return results

async def collect_all_news() -> str:
      loop = asyncio.get_event_loop()
    all_lines = []
    for query in SEARCH_QUERIES:
              results = await loop.run_in_executor(None, fetch_news, query)
              for r in results:
                            if r["title"]:
                                              all_lines.append(
                                                                    f"- {r['title']}\n  摘要：{r['body']}\n  連結：{r['url']}"
                                              )
                                  if not all_lines:
                                            return "今日未找到相關新聞。"
                                        return "\n\n".join(all_lines[:12])

      def summarize_with_gemini(raw_news: str) -> str:
            model = genai.GenerativeModel("gemini-2.5-flash-preview-04-17")
            today = datetime.now(TAIPEI_TZ).strftime("%Y/%m/%d")
            prompt = f"""你是一位 AI 研究助理，每天幫碩士生整理與論文相關的新聞。

        論文主題：基於多代理人架構（Multi-Agent）之觀光工廠虛擬導覽員系統，研究 LangGraph vs AutoGen，使用 RAG + ChromaDB，評估幻覺率與跨域污染。

        以下是今天（{today}）收集到的原始搜尋結果：

        {raw_news}

        請用繁體中文整理成 3～5 則重點新聞摘要，格式如下：

        📌 標題（與論文的關聯點）
        > 一句話說明內容重點
        🔗 連結（如果有的話）

        最後加一行「🧠 今日洞察：」寫一句與論文研究最相關的觀察或啟發。

        整體控制在 600 字以內。"""
            response = model.generate_content(prompt)
            return response.text

intents = discord.Intents.default()
bot = discord.Client(intents=intents)

async def send_daily_news():
      channel = bot.get_channel(CHANNEL_ID)
    if channel is None:
              print(f"找不到頻道 {CHANNEL_ID}")
              return
          today_str = datetime.now(TAIPEI_TZ).strftime("%Y/%m/%d")
    await channel.send(f"⏰ {today_str} 早安！正在為你收集 AI 研究新聞...")
    try:
              raw_news = await collect_all_news()
              summary  = await asyncio.get_event_loop().run_in_executor(
                  None, summarize_with_gemini, raw_news
              )
              header = (
                  f"📰 Multi-Agent & RAG 每日簡報 · {today_str}\n"
                  f"{'─' * 40}\n"
              )
              full = header + summary
              while len(full) > 1900:
                            split_at = full.rfind("\n", 0, 1900) or 1900
                            await channel.send(full[:split_at])
                            full = full[split_at:]
                        await channel.send(full)
except Exception as e:
        await channel.send(f"❌ 新聞收集失敗：{e}")

async def scheduler():
      await bot.wait_until_ready()
    print("Bot 已上線，等待每日 07:00 發送...")
    while not bot.is_closed():
              now    = datetime.now(TAIPEI_TZ)
        target = now.replace(hour=7, minute=0, second=0, microsecond=0)
        if now >= target:
                      target += timedelta(days=1)
                  wait_seconds = (target - now).total_seconds()
        print(f"下次發送：{target.strftime('%Y/%m/%d %H:%M')} (等待 {wait_seconds/3600:.1f} 小時)")
        await asyncio.sleep(wait_seconds)
        await send_daily_news()

@bot.event
async def on_ready():
      print(f"已登入為 {bot.user}")
    asyncio.ensure_future(scheduler())

@bot.event
async def on_message(message):
      if message.author == bot.user:
                return
            if message.content.strip() == "!news":
                      await message.channel.send("🔍 手動觸發新聞收集中...")
                      await send_daily_news()

if __name__ == "__main__":
      bot.run(DISCORD_TOKEN)
