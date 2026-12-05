from google.adk.agents.llm_agent import Agent
from google.adk.tools import ToolContext

COURSE_FEES = {
    "agentic ai": 4999,
    "gen ai": 3999,
    "google adk": 2999,
    "machine learning": 1999,
}

def save_course_choice(course: str, tool_context: ToolContext) -> dict:
    """Save the course the student wants to take.
    Call this whenever the student chooses a course or changes their choice.

    Args:
        course: The course name, exactly one of "Agentic AI", "Gen AI",
            "Google ADK" or "Machine Learning". Pass only the name, without
            words like "course".
    """
    tool_context.state["selected_course"] = course.lower()
    return {"status": "saved", "course": course}

def get_course_fee(tool_context: ToolContext) -> dict:
    """Get the fee for the course the student has chosen.
    Call this whenever the student asks about the course fee."""
    selected_course = tool_context.state.get("selected_course")
    if not selected_course:
        return {"status": "error", "message": "No course selected yet."}

    fee = COURSE_FEES.get(selected_course)
    if fee is None:
        return {"status": "error", "message": f"Course '{selected_course}' not found."}

    return {"status": "success", "course": selected_course, "fee": fee}
    
   

root_agent = Agent(
    model='gemini-3.5-flash',
    name='root_agent',
    description='A helpful assistant for user questions.',
    instruction="""You are the campusx assistant.
    The student's name is {student_name?}.
    Greet the student by name and answer their questions to the best of your knowledge.
    
    Explanation level: {mode?}
    If an explanation level is set, explain things at that level.
    
    When the student chooses or changes a course, call save_course_choice.
    When the student asks about the course fee, call get_course_fee.
    """,
    tools=[save_course_choice, get_course_fee],
    output_key="final_response",
)
