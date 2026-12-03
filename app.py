
from flask import Flask, render_template, request
from dotenv import load_dotenv
from groq import Groq
import os
import markdown
import bleach
import json

# Initialize Flask application
app = Flask(__name__)

# Load environment variables
load_dotenv()

# Get Groq API key
api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError(
        "GROQ_API_KEY is missing. Please check your .env file."
    )

# Initialize Groq client
client = Groq(api_key=api_key)


# -------------------------------
# HOME PAGE
# -------------------------------

@app.route('/')
def home():
    return render_template('index.html')


# -------------------------------
# TRIP PLANNING PAGE
# -------------------------------

@app.route('/plan')
def plan():
    return render_template('plan.html')


# -------------------------------
# GENERATE AI TRAVEL ITINERARY
# -------------------------------


@app.route('/generate', methods=['POST'])
def generate():

    # Get details from the form
    destination = request.form.get('destination', '').strip()
    start_date = request.form.get('start_date', '').strip()
    interest = request.form.get('interest', '').strip()

    # Validate numerical inputs
    try:
        days = int(request.form.get('days', 0))
        travelers = int(request.form.get('travelers', 0))
        budget = float(request.form.get('budget', 0))

    except ValueError:
        return "Please enter valid numbers for days, travelers and budget.", 400

    # Validate user inputs
    if not destination:
        return "Please enter a destination.", 400

    if not start_date:
        return "Please select a starting date.", 400

    if days < 1 or days > 30:
        return "Trip duration must be between 1 and 30 days.", 400

    if travelers < 1 or travelers > 50:
        return "Number of travelers must be between 1 and 50.", 400

    if budget <= 0:
        return "Please enter a valid budget.", 400

    if not interest:
        return "Please select a travel interest.", 400

    # Create AI prompt
    prompt = f"""
You are a practical travel planning assistant.

Create a realistic travel itinerary using these details:

Destination: {destination}
Starting Date: {start_date}
Number of Days: {days}
Number of Travelers: {travelers}
Total Group Budget: Rs. {budget}
Travel Interest: {interest}

Return ONLY valid JSON in this structure:

{{
    "introduction": "Short trip introduction",
    "itinerary": [
        {{
            "day": 1,
            "date": "YYYY-MM-DD",
            "theme": "Day theme",
            "morning": "Morning activities",
            "afternoon": "Afternoon activities",
            "evening": "Evening activities",
            "food": "Local food suggestions",
            "expenses": {{
                "accommodation": 0,
                "transport": 0,
                "food": 0,
                "activities": 0,
                "miscellaneous": 0
            }}
        }}
    ],
    "travel_tips": [
        "Travel tip 1",
        "Travel tip 2"
    ]
}}

IMPORTANT RULES:

1. Generate exactly {days} days.
2. Include the correct date for every day.
3. All expense amounts must be numbers, not strings.
4. Expense amounts must represent the total group cost.
5. Do not include a separate budget total. Python will calculate it.
6. Keep the budget realistic for {travelers} travelers.
7. Do not invent exact ticket prices or opening hours.
8. Suggest real places in the destination.
9. Keep activities practical and safe.
10. Return valid JSON without Markdown code fences.
11. Do not include extra text outside the JSON.
12. Make sure every day has all five expense categories.

Additional planning rules:
1. Suggest only well-known attractions in the selected destination.
2. Do not invent names of waterfalls, parks, beaches, hotels or tourist attractions.
3. If unsure about a location, do not include it as a confirmed attraction.
4. All expense amounts must represent the total cost for the entire group, not one person.
5. Calculate accommodation based on the actual number of nights.
6. Avoid repeating accommodation charges for departure days when no overnight stay is needed.
7. Keep the total estimated expenses within the user's budget whenever reasonably possible.
8. Clearly mention that all expense amounts are estimates.
9. Recommend only genuine tourist attractions located in or near the selected destination.
10. Never create fictional place names or combine locality names with beaches, parks or waterfalls.
11. For trips between distant destinations, allocate a reasonable transport budget based on distance and number of travelers.
12. Match daily activities to the user's selected interest.
13. For Adventure, prioritize suitable activities such as trekking, boating, hiking and outdoor exploration where available.
14. Do not repeat the same attraction or activity on multiple days.
15. If a destination has limited activities for the selected interest, suggest nearby alternatives and clearly identify them.
16. The sum of all daily expenses must never exceed the user's total budget.
17. Before returning the JSON response, calculate the sum of all expense categories across all days.
18. If the estimated expenses exceed the budget, reduce accommodation, transport, food or activity costs realistically.
19. Prioritize essential expenses and do not remove important travel activities just to meet the budget.
20. Ensure the final estimated expenses are within the given budget.
"""

    try:

        # Call Groq API
        response = client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=[
                {"role": "user", "content": prompt}
            ],
            temperature=0.5,
            max_completion_tokens=5000
        )

        # Get AI response
        ai_response = response.choices[0].message.content or ""

        # Remove accidental Markdown code fences
        ai_response = ai_response.replace("```json", "")
        ai_response = ai_response.replace("```", "").strip()

        # Convert JSON response into Python dictionary
        trip_data = json.loads(ai_response)

        # Get daily itinerary
        daily_plans = trip_data.get("itinerary", [])

        if not isinstance(daily_plans, list) or len(daily_plans) != days:
            raise ValueError("AI generated an incorrect number of days.")

        # Initialize expense calculations
        total_expenses = 0
        itinerary_text = ""

        # Store category-wise expenses
        category_totals = {
            "Accommodation": 0,
            "Transport": 0,
            "Food": 0,
            "Activities": 0,
            "Miscellaneous": 0
        }

        # Add introduction
        itinerary_text += (
            "## " +
            trip_data.get("introduction", "Your Travel Plan") +
            "\n\n"
        )

        # Process each day
        for day_plan in daily_plans:

            expenses = day_plan.get("expenses", {})

            accommodation = float(expenses.get("accommodation", 0))
            transport = float(expenses.get("transport", 0))
            food = float(expenses.get("food", 0))
            activities = float(expenses.get("activities", 0))
            miscellaneous = float(expenses.get("miscellaneous", 0))

            # Calculate daily total
            day_total = (
                accommodation + transport + food
                + activities + miscellaneous
            )

            # Add to overall total
            total_expenses += day_total

            # Add to category totals
            category_totals["Accommodation"] += accommodation
            category_totals["Transport"] += transport
            category_totals["Food"] += food
            category_totals["Activities"] += activities
            category_totals["Miscellaneous"] += miscellaneous

            # Add daily itinerary
            itinerary_text += f"""
### Day {day_plan.get('day', '')}: {day_plan.get('date', '')}

**Theme:** {day_plan.get('theme', '')}

**Morning:** {day_plan.get('morning', '')}

**Afternoon:** {day_plan.get('afternoon', '')}

**Evening:** {day_plan.get('evening', '')}

**Local Food:** {day_plan.get('food', '')}

#### Estimated Expenses

| Category | Cost (Rs.) |
|---|---:|
| Accommodation | {accommodation:.2f} |
| Transport | {transport:.2f} |
| Food | {food:.2f} |
| Activities | {activities:.2f} |
| Miscellaneous | {miscellaneous:.2f} |
| **Total Day Expense** | **{day_total:.2f}** |

---
"""

        # Calculate remaining budget
        remaining_budget = budget - total_expenses

        # Add overall budget summary
        itinerary_text += f"""
## Overall Budget Summary

| Category | Amount (Rs.) |
|---|---:|
| Total Budget | {budget:.2f} |
| Estimated Expenses | {total_expenses:.2f} |
| Remaining Budget | {remaining_budget:.2f} |

"""

        # Add travel tips
        itinerary_text += "## Useful Travel Tips\n\n"

        for tip in trip_data.get("travel_tips", []):
            itinerary_text += f"- {tip}\n"

        # Add budget warning
        if remaining_budget < 0:
            itinerary_text += (
                "\n**Budget Warning:** Your estimated expenses "
                "exceed your available budget. Consider reducing "
                "some activities or choosing cheaper accommodation.\n"
            )

        # Convert Markdown into HTML
        formatted_itinerary = markdown.markdown(
            itinerary_text,
            extensions=["tables"]
        )

        # Sanitize HTML
        allowed_tags = list(bleach.sanitizer.ALLOWED_TAGS) + [
            "h1", "h2", "h3", "h4",
            "p", "br", "hr",
            "ul", "ol", "li",
            "strong", "em",
            "table", "thead", "tbody",
            "tr", "th", "td"
        ]

        formatted_itinerary = bleach.clean(
            formatted_itinerary,
            tags=allowed_tags,
            attributes={},
            strip=True
        )

        # Display result
        return render_template(
            "result.html",
            destination=destination,
            start_date=start_date,
            days=days,
            travelers=travelers,
            budget=budget,
            interest=interest,
            itinerary=formatted_itinerary,
            category_totals=category_totals
        )

    except Exception as e:

        print("Itinerary generation error:", str(e))

        return (
            "Sorry, we couldn't generate your travel plan. "
            "Please try again.",
            500
        )


# -------------------------------
# TEST GROQ API CONNECTION
# -------------------------------

@app.route('/test-groq')
def test_groq():

    try:

        response = client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=[
                {
                    "role": "user",
                    "content": "Say: Groq connection successful!"
                }
            ]
        )

        return response.choices[0].message.content

    except Exception as e:

        print("Groq API error:", str(e))

        return "Groq connection failed. Check the terminal.", 500


# -------------------------------
# RUN APPLICATION
# -------------------------------

if __name__ == '__main__':
    app.run(debug=True)
