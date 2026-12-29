"""Token categories (CPAL entry order) and the two built-in palettes."""

CATEGORIES = ["keyword", "type", "string", "escape", "number", "comment",
              "mark", "attribute", "directive", "function", "member"]

LIGHT = dict(keyword="#9B2393", type="#3900A0", string="#C41A16", escape="#8A4B00",
             number="#1C00CF", comment="#5D6C79", mark="#36424D", attribute="#815F03",
             directive="#643820", function="#22646B", member="#6C36A9")

DARK = dict(keyword="#FC5FA3", type="#5DD8FF", string="#FC6A5D", escape="#FFB38A",
            number="#D0BF69", comment="#7F8C98", mark="#B8C4CF", attribute="#CC9768",
            directive="#FD8F3F", function="#67B7A4", member="#A9A0FF")
