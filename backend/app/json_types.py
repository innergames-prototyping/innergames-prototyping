"""Types for JSON whose shape another program sets."""

JsonObject = dict[str, object]
"""A JSON object whose shape this app does not set, such as a JSON schema for a model call or the
designer numbers the analysis kit reads. Code that reads a value from it narrows the value first."""
