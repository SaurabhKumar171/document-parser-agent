from dotenv import load_dotenv
from app.agent import ask_agent

load_dotenv()

result = ask_agent(
    "A project costs 50000 rupees. "
    "GST is 18%. Calculate the total cost including GST."
)

print("\nFinal answer:")
print(result["answer"])

print("\nExecution history:")
for item in result["history"]:
    print(item)