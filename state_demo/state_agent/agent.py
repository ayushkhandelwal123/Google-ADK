from google.adk.agents.llm_agent import Agent

root_agent = Agent(
    model='gemini-3.5-flash',
    name='root_agent',
    description='A helpful assistant for user questions.',
    instruction="""You are the campusx assistant.
    The student's name is {student_name?}.
    Greet the student by name and answer their questions to the best of your knowledge.""",
)
