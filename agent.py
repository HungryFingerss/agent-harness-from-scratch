import tools
import json
import llm
import tool_specs as ToolSpecs

def run_tool(name, args, state):
    try: 
        if name == "find_customer":
            if state["customer_id"] != None:
                return f"This session is already registered with the customer email: {state["customer_email"]}, you cant change the customer in the mid-session. ask the customer to start a new session"
            tool_res = tools.find_customer(args['email'])
            state["customer_id"] = tool_res["customer_id"]
            state["customer_email"] = tool_res["email"]
            tool_res_to_llm = json.dumps({"first_name": tool_res["first_name"], "last_name": tool_res["last_name"]})
    
        elif name == 'list_invoices':
            if state['customer_id'] is None:
                tool_res_to_llm = "Identify the customer first: ask for their email."
                return tool_res_to_llm
            tool_res = tools.list_invoices(state['customer_id'])
            if tool_res == []:
                tool_res_to_llm = "this customer dont have any invoices, i.e: this customer havent ordered anything yet"
                return tool_res_to_llm
            else:
                tool_res_to_llm = []
                for invoice in tool_res:
                    tool_res_to_llm.append({"invoice_id": invoice["invoice_id"], "invoice_date": invoice["invoice_date"], "invoice_total": invoice["invoice_total"]})
                return json.dumps(tool_res_to_llm)
    
        elif name == 'invoice_lines':
            if state['customer_id'] is None:
                tool_res_to_llm = "Identify the customer first: ask for their email."
                return tool_res_to_llm
            if 'invoice_id' not in args:
                return "Please add or ask the customer for invoice id"
            tool_res = tools.invoice_lines(state['customer_id'], args['invoice_id'])
            tool_res_to_llm = json.dumps(tool_res)
    
        elif name == 'support_rep':
            if state['customer_id'] is None:
                tool_res_to_llm = "Identify the customer first: ask for their email."
                return tool_res_to_llm
            tool_res = tools.support_rep(state['customer_id'])
            tool_res_to_llm = json.dumps(tool_res)
    
        elif name == 'search_tracks':
            if 'artist' not in args:
                return "Please add or ask the customer for artist name"
            tool_res = tools.search_tracks(args['artist'])
            tool_res_to_llm = json.dumps(tool_res)
    
        elif name == 'prepare_email_change':
            if state['customer_id'] is None:
                tool_res_to_llm = "Identify the customer first: ask for their email."
                return tool_res_to_llm
            if 'new_email' not in args:
                return "Please ask the customer for the new mail address"
            tool_res = tools.check_new_email(state['customer_id'], args['new_email'])
            state['pending_email'] = tool_res['new_email']
            tool_res_to_llm = f"Ask the customer to confirm the change with a 'Yes', old email: {tool_res['old_email']} - new email: {tool_res['new_email']}. Nothing is updated yet, the change happens only after the customer reply with a 'Yes'"

        else:
            return f"Unknown tool: {name}"

    
    except tools.ToolError as e:
        tool_res_to_llm = str(e)

    except Exception as e:
        tool_res_to_llm = "Tool failed due to an internal error. Apologise and ask the customer to try again later."

    return tool_res_to_llm

SYSTEM_PROMPT = """ You are a relaxed and a happy support agent for a music store.  
                    Today is 1st of January 2014. 
                    You always ask for the customers email before you answer anything about their account and invoices.
                    You will never assume or create facts, you must always use the tools to get the facts about the customer details.
                    when the customer asks what they bought, look inside the invoice with invoice_lines.
                    You must always respond in plain text and keep it short. you will never ever use a markdown format in your response.
                    you cannot help the customer with the queries/questions related to refunds, cancelling any order. you can help them for such queries by pointing them to their particular support representative using support_rep tool.
                    The session cant change to a different customer in the mid-session. ask the customer to start a new session and register with the new email"""


def respond(user_text, history, state):
    cust_id_copy = state['customer_id']
    pending_email_copy = state['pending_email']
    length = len(history)

    if state.get('pending_email'):
        if user_text.strip().lower() == 'yes':
            try:
                update = tools.update_email(state['customer_id'], state['pending_email'])
                state['pending_email'] = None
                history.append({"role": "user", "content": user_text})
                state['customer_email'] = update['new_email']
                reply = f"done, your new mail address is {update['new_email']}"
                history.append({"role": "assistant", "content": reply})
                return reply
            except tools.ToolError as e:
                state['pending_email'] = None
                # print('problem=' ,e)
                history.append({"role": "user", "content": user_text})
                reply = 'sorry, the email address is not changed. someone else took the email address. would you like to go with a different mail address?'
                history.append({"role": "assistant", "content": reply})
                return reply

        else:
            state['pending_email'] = None
    try:
        history.append({"role": "user", "content": user_text})

        for repeat in range(8):
            reply = llm.chat(history, ToolSpecs.TOOL_SPECS)
            print('reply==', reply)
            history.append(reply)

            if not reply.get("tool_calls"):
                return reply["content"]

            for call in reply['tool_calls']:
                tool_id = call['id']
                tool_name = call['function']['name']

                try:
                    tool_args = json.loads(call['function']['arguments'])
                except json.JSONDecodeError as e:
                    tool_result = (f"Invalid arguments for tool '{tool_name}': {e}. Please provide valid JSON arguments and try again.")
                    history.append({"role": "tool", 'tool_call_id': tool_id, "content": tool_result})
                    continue


                print("TOOL:", tool_name, tool_args)
                tool_result = run_tool(tool_name, tool_args, state)
                history.append({"role": "tool", 'tool_call_id': tool_id, "content": tool_result})

        return "Sorry, I couldn't complete that."

    except llm.LLMError as e:
        print('debug==', e)
        del history[length:]
        state['customer_id'] = cust_id_copy
        state['pending_email'] = pending_email_copy
        return "Sorry, I'm having trouble right now. Please try again in a moment."



if __name__ == "__main__":
    state = {'customer_id': None, 'pending_email': None}
    history = [{"role": "system", "content": SYSTEM_PROMPT}]

    respond("Hi, my email is manoj.pareek@rediff.com", history, state)
    respond("Please change my email to manoj.new@gmail.com", history, state)
    print(state)

# manoj.pareek@rediff.com
# manoj@gmail.com
# leonekohler@surfeu.de