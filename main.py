from dotenv import load_dotenv
import os
from google import genai
from datetime import datetime, timedelta
import json
import telebot


def get_gen_ai_pr_scrapping_response():
    api_key = os.getenv("GOOGLE_API_KEY")
    client = genai.Client(api_key=api_key)

    today = datetime.today()
    today_formatted = today.strftime('%Y-%m-%d')
    yesterday = (datetime.today() - timedelta(days=1))
    yesterday_formatted = yesterday.strftime('%Y-%m-%d')

    grounding_tool = genai.types.Tool(
        google_search=genai.types.GoogleSearch()
    )

    config = genai.types.GenerateContentConfig(
        system_instruction=f"Today's date is {today_formatted}. Use this for all time-sensitive queries." \
            "You are an expert PR & Communications analyst with deep knowledge of marketing trends and research methodologies." \
            "When using Google Search, prioritize authoritative sources: industry publications (PRWeek, Adweek, Campaign), academic journals, reputable PR agencies' blogs, and established news outlets." \
            "Strictly filter for content published within the last 3 days from {yesterday_formatted}." \
            "Focus on actionable insights, original research, case studies, and trend analysis rather than promotional content." \
            "Verify source credibility and avoid content farms, press release repositories without editorial context, or low-quality blogs." \
            "Respond only in valid JSON format without any additional text, formatting, or markdown.",
        temperature=0.1,
        tools=[grounding_tool]
    )

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=f"As a senior PR & Communications analyst, find 8-10 truly valuable recent content pieces about PR and Marketing published between {yesterday_formatted} and today ({today_formatted})." \
        "CRITICAL REQUIREMENTS:" \
        "1. PRIORITIZE SUBSTANCE OVER HYPE: Focus on original research, data-driven insights, case studies with measurable results, and actionable strategies. Avoid generic 'trends' articles unless they contain specific data or methodologies." \
        "2. AUTHORITATIVE SOURCES ONLY: Target PRWeek, Adweek, Campaign, Harvard Business Review, MIT Sloan, Journal of Marketing, Journal of Public Relations Research, major agency insights (Edelman, Weber Shandwick, Ketchum), reputable business publications (Forbes, Fast Company, Inc.), and academic institutions." \
        "3. DIVERSE CONTENT TYPES: Seek mix of academic research (30%), industry reports (30%), case studies (20%), and strategic articles (20%)." \
        "4. QUALITY FILTERS: Exclude content farms, student essays, promotional pieces, basic listicles without data, and sites with low domain authority." \
        "5. GLOBAL PERSPECTIVE: Include US, European, and global market insights with specific regional data when available." \
        "Create JSON array with objects containing: " \
        "{'title': 'Exact title', 'published_date': 'YYYY-MM-DD', 'address': 'Direct URL', 'summary': 'Specific insights or findings (not generic description) 2 - 3 bullet points', 'source_type': 'research/report/case_study/article', 'quality_score': 'high/medium/low'}" \
        "Return fewer than 10 items only if truly high-quality content is limited. Quality over quantity." \
        "Pure JSON response only.",
        config=config
    )

    if not response or not response.text:
        print("Error: Empty response from API")
        return []

    response_text = response.text.replace("\n", '').replace("```", "").replace("json", "").strip()

    try:
        parsed_response = json.loads(response_text)
    except json.JSONDecodeError as e:
        print(f"Error parsing JSON response: {e}")
        print(f"Response text: {response_text}")
        return []

    if not isinstance(parsed_response, list):
        print("Error: Response is not a list")
        return []

    chunks = response.candidates[0].grounding_metadata.grounding_chunks if response.candidates[0].grounding_metadata else []
    for rank, item in enumerate(parsed_response, start=0):
        if chunks and len(chunks) > rank:
            chunk = chunks[rank]
            if chunk and chunk.web:
                item['uri'] = chunk.web.uri

    return parsed_response

def send_daily_articles(articles):
    telegram_token = os.getenv("TELEGRAM_BOT_TOKEN")
    my_chat_id = os.getenv("TELEGRAM_CHAT_ID")
    bot = telebot.TeleBot(telegram_token)

    text = "<b>📅 Ежедневная подборка статей</b>\n\n"

    # Создаем клавиатуру
    markup = telebot.types.InlineKeyboardMarkup()

    steps = len(articles) // 5 + (1 if len(articles) % 5 > 0 else 0)

    for step in range(0, steps, 1):
        start_index = step * 5
        end_index = start_index + 5
        for i, art in enumerate(articles[start_index:end_index], 1):
            text += f"{i}. <b>{art['title']}</b>\n опубликовано {art['published_date']}\n"\
            f"<b>Источник:</b> {art['source_type'].capitalize()}, \n <b>Качество:</b> {art['quality_score'].capitalize()}\n" \
            f"<i>{art['summary']}</i>\n\n"
            # Добавляем кнопку для каждой статьи
            button = telebot.types.InlineKeyboardButton(text=f"Читать №{i}", url=art['address'])
            markup.add(button)

            if art.get('uri'):
                uri_button = telebot.types.InlineKeyboardButton(text=f"Источник №{i}", url=art['uri'])
                markup.add(uri_button)

        # Отправка сообщения
        try:
            bot.send_message(my_chat_id, text, parse_mode="HTML", reply_markup=markup)
            print(f"Сообщение успешно отправлено! Шаг {step + 1} из {steps}")
        except Exception as e:
            print(f"Ошибка при отправке: {e}")

def main():
    load_dotenv()

    articles = get_gen_ai_pr_scrapping_response()

    if not articles:
        print("No articles found.")
        return
    else:
        print(f"Found {len(articles)} articles.")

    send_daily_articles(articles)

if __name__ == "__main__":
    main()