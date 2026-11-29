import agent

state = {'customer_id': None, 'customer_email': None, "pending_email": None}
history = [{"role": "system", "content": agent.SYSTEM_PROMPT}]

print("Welcome to the music store! Type 'quit' to leave.")

while True:
    user_text = input("you = ")

    if user_text == "quit":
        print("Goodbye!")
        break

    answer = agent.respond(user_text, history, state)
    print("Agent = ", answer)