-- {{< input key >}}: a value only a person may supply (report rule 4).
-- Reads data/inputs.json next to document.qmd (module contract section 4.4).
-- With a value it prints "value unit" and the source note as a footnote; otherwise a
-- highlighted "INPUT NEEDED: key". Values are document data: emitted as Pandoc text only,
-- never parsed as Markdown and never as raw Word or Typst code.

local KEY_PATTERN = "^[a-z][a-z0-9_]*$"
local MAX_KEY_LENGTH = 64

local inputs = nil -- read once per render

local function load_inputs()
  if inputs ~= nil then
    return inputs
  end
  inputs = {}
  local folder = pandoc.path.directory(quarto.doc.input_file)
  local file = io.open(pandoc.path.join({ folder, "data", "inputs.json" }), "r")
  if file == nil then
    return inputs
  end
  local text = file:read("a")
  file:close()
  local ok, decoded = pcall(pandoc.json.decode, text, false)
  if ok and type(decoded) == "table" then
    inputs = decoded
  else
    quarto.log.warning("data/inputs.json is not valid JSON; every input shows INPUT NEEDED")
  end
  return inputs
end

local function as_text(value)
  if type(value) == "string" then
    return value
  elseif type(value) == "number" then
    return tostring(value)
  end
  return ""
end

local function needed(key)
  local text = pandoc.Inlines("INPUT NEEDED: " .. key)
  if quarto.doc.is_format("docx") then
    return pandoc.Span(text, { ["custom-style"] = "Quorum Input Needed" })
  elseif quarto.doc.is_format("typst") then
    local inlines = pandoc.Inlines({ pandoc.RawInline("typst", "#quorum-input[") })
    inlines:extend(text)
    inlines:insert(pandoc.RawInline("typst", "]"))
    return inlines
  end
  return pandoc.Strong(text)
end

return {
  ["input"] = function(args)
    local key = args[1] and pandoc.utils.stringify(args[1]) or ""
    if #key > MAX_KEY_LENGTH or not key:match(KEY_PATTERN) then
      return needed("invalid key")
    end

    local entry = load_inputs()[key]
    local value = type(entry) == "table" and as_text(entry.value) or ""
    if value == "" then
      return needed(key)
    end

    local unit = as_text(entry.unit)
    local result = pandoc.Inlines(unit == "" and value or (value .. " " .. unit))
    local note = as_text(entry.source_note)
    if note ~= "" then
      result:insert(pandoc.Note({ pandoc.Para(pandoc.Inlines("Source: " .. note)) }))
    end
    return result
  end,
}
