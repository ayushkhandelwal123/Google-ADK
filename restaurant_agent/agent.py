"""Spice Garden ordering assistant: shows the three scopes of ADK session state.

- app:  keys are shared by every user and every session of this app
        (restaurant name, currency, menu).
- user: keys belong to one user and carry over to all of that user's sessions
        (name, diet, spice level, order history).
- keys without a prefix belong to the current session only (the cart).
"""

from google.adk.agents.callback_context import CallbackContext
from google.adk.agents.llm_agent import Agent
from google.adk.tools import ToolContext

MENU = {
    "Paneer Butter Masala": {"type": "veg", "price": 280},
    "Dal Makhani": {"type": "veg", "price": 220},
    "Veg Biryani": {"type": "veg", "price": 240},
    "Masala Dosa": {"type": "veg", "price": 150},
    "Butter Chicken": {"type": "non-veg", "price": 340},
    "Chicken Biryani": {"type": "non-veg", "price": 300},
    "Mutton Rogan Josh": {"type": "non-veg", "price": 420},
    "Fish Curry": {"type": "non-veg", "price": 360},
}

DIETS = ("veg", "non-veg")
SPICE_LEVELS = ("mild", "medium", "hot")


# ---------------------------------------------------------------
# App state: set once, then shared by every user and session
# ---------------------------------------------------------------
def init_app_state(callback_context: CallbackContext) -> None:
    """Seed the app-wide state the first time the agent runs."""
    state = callback_context.state
    if "app:menu" not in state:
        state["app:restaurant_name"] = "Spice Garden"
        state["app:currency"] = "INR"
        state["app:menu"] = MENU


def _find_dish(dish: str, menu: dict) -> str | None:
    """Return the menu's spelling of a dish name, matched case-insensitively."""
    for name in menu:
        if name.lower() == dish.strip().lower():
            return name
    return None


def _order_total(order: list[dict]) -> int:
    return sum(item["price"] * item["quantity"] for item in order)


# ---------------------------------------------------------------
# User state: preferences that follow the customer across sessions
# ---------------------------------------------------------------
def set_preferences(
    tool_context: ToolContext,
    name: str | None = None,
    diet: str | None = None,
    spice_level: str | None = None,
) -> dict:
    """Save the customer's name, diet or spice level. They are remembered in
    all of the customer's future conversations.
    Call this whenever the customer tells you any of these. Pass only the
    values they gave you.

    Args:
        name: The customer's name.
        diet: Either "veg" or "non-veg".
        spice_level: One of "mild", "medium" or "hot".
    """
    state = tool_context.state
    saved = {}

    if diet is not None:
        diet = diet.strip().lower()
        if diet not in DIETS:
            return {"status": "error", "message": f"diet must be one of {DIETS}."}
    if spice_level is not None:
        spice_level = spice_level.strip().lower()
        if spice_level not in SPICE_LEVELS:
            return {
                "status": "error",
                "message": f"spice_level must be one of {SPICE_LEVELS}.",
            }

    if name is not None:
        state["user:name"] = name.strip()
        saved["name"] = state["user:name"]
    if diet is not None:
        state["user:diet"] = diet
        saved["diet"] = diet
    if spice_level is not None:
        state["user:spice_level"] = spice_level
        saved["spice_level"] = spice_level

    if not saved:
        return {"status": "error", "message": "No preference given."}
    return {"status": "saved", "preferences": saved}


def show_menu(tool_context: ToolContext) -> dict:
    """Get the menu with prices. A veg customer sees only veg dishes.
    Call this whenever the customer asks for the menu or for recommendations."""
    menu = tool_context.state.get("app:menu", {})
    diet = tool_context.state.get("user:diet")

    dishes = [
        {"dish": name, "type": info["type"], "price": info["price"]}
        for name, info in menu.items()
        if diet != "veg" or info["type"] == "veg"
    ]
    return {
        "status": "success",
        "currency": tool_context.state.get("app:currency"),
        "filtered_for_diet": diet,
        "dishes": dishes,
    }


# ---------------------------------------------------------------
# Session state: the cart for this conversation only
# ---------------------------------------------------------------
def add_to_order(
    dish: str,
    tool_context: ToolContext,
    quantity: int = 1,
    confirmed_non_veg: bool = False,
) -> dict:
    """Add a dish to the customer's current order.
    Call this whenever the customer orders a dish.

    If a veg customer orders a non-veg dish, the dish is not added and a
    warning is returned instead. Pass the warning on to the customer, and if
    they still want the dish, call this again with confirmed_non_veg=True.

    Args:
        dish: The dish name exactly as it appears on the menu.
        quantity: How many plates to add. Defaults to 1.
        confirmed_non_veg: True only after a veg customer has been warned and
            has confirmed they still want this non-veg dish.
    """
    state = tool_context.state
    menu = state.get("app:menu", {})

    name = _find_dish(dish, menu)
    if name is None:
        return {"status": "error", "message": f"'{dish}' is not on the menu."}
    if quantity < 1:
        return {"status": "error", "message": "quantity must be at least 1."}
    if (
        state.get("user:diet") == "veg"
        and menu[name]["type"] == "non-veg"
        and not confirmed_non_veg
    ):
        return {
            "status": "needs_confirmation",
            "message": (
                f"'{name}' is non-veg but the customer's diet is veg. It was not "
                "added. Warn the customer and ask if they still want it."
            ),
        }

    # Build a new list instead of changing the stored one in place, so ADK
    # records the change as a state update.
    order = [dict(item) for item in state.get("current_order", [])]
    for item in order:
        if item["dish"] == name:
            item["quantity"] += quantity
            break
    else:
        order.append({"dish": name, "price": menu[name]["price"], "quantity": quantity})

    state["current_order"] = order
    return {"status": "added", "order": order, "total": _order_total(order)}


def remove_from_order(dish: str, tool_context: ToolContext) -> dict:
    """Remove a dish from the customer's current order.
    Call this whenever the customer wants to take a dish out of their order.

    Args:
        dish: The dish name exactly as it appears on the menu.
    """
    state = tool_context.state
    order = state.get("current_order", [])

    name = _find_dish(dish, {item["dish"]: item for item in order})
    if name is None:
        return {"status": "error", "message": f"'{dish}' is not in the order."}

    order = [dict(item) for item in order if item["dish"] != name]
    state["current_order"] = order
    return {"status": "removed", "order": order, "total": _order_total(order)}


def place_order(tool_context: ToolContext) -> dict:
    """Place the customer's current order and return the bill.
    Call this only when the customer confirms they want to place the order."""
    state = tool_context.state
    order = state.get("current_order", [])
    if not order:
        return {"status": "error", "message": "The order is empty."}

    placed = {
        "items": order,
        "spice_level": state.get("user:spice_level"),
        "total": _order_total(order),
    }
    # The order moves from this session's cart to the customer's history.
    state["user:order_history"] = state.get("user:order_history", []) + [placed]
    state["current_order"] = []

    return {"status": "placed", "currency": state.get("app:currency"), **placed}


root_agent = Agent(
    model="gemini-3.5-flash",
    name="restaurant_agent",
    description="Takes food orders for the Spice Garden restaurant.",
    instruction="""You are the ordering assistant for {app:restaurant_name}.
    All prices are in {app:currency}.

    What you know about this customer (empty means not known yet):
    - Name: {user:name?}
    - Diet: {user:diet?}
    - Spice level: {user:spice_level?}
    - Past orders: {user:order_history?}

    Greet the customer by name if you know it. If their diet or spice level
    is not known, ask for it before they order, and save it with
    set_preferences. Whenever they tell you their name, diet or spice level,
    save it with set_preferences.

    Use show_menu to list dishes and make recommendations; never invent
    dishes or prices. Use add_to_order and remove_from_order to change the
    order, and tell the customer the running total. If a veg customer orders
    a non-veg dish, warn them that it is non-veg; add it only if they confirm,
    by calling add_to_order again with confirmed_non_veg=True. Before calling
    place_order, read the order back and ask the customer to confirm.
    """,
    tools=[set_preferences, show_menu, add_to_order, remove_from_order, place_order],
    before_agent_callback=init_app_state,
)
