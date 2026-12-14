-- Filtro do pandoc usado só na geração do PDF.
-- Troca o travessão dos títulos por dois-pontos: "X1 — Título" vira "X1: Título".
-- O RELATORIO.md mantém o travessão nos títulos dos experimentos, porque o validador
-- da entrega (ferramentas/validar_entrega.py) só reconhece as seções nesse formato.

local function sem_travessao(inlines)
  local saida = pandoc.List()
  for _, item in ipairs(inlines) do
    if item.t == "Str" and (item.text == "—" or item.text == "–") then
      if #saida > 0 and saida[#saida].t == "Space" then
        saida:remove(#saida)
      end
      if #saida > 0 and saida[#saida].t == "Str" then
        saida[#saida] = pandoc.Str(saida[#saida].text .. ":")
      end
    else
      saida:insert(item)
    end
  end
  return saida
end

function Header(el)
  el.content = sem_travessao(el.content)
  return el
end

-- Caminhos de arquivo em código (com "/") podem quebrar de linha depois de "/" e de "_",
-- para não estourar a margem. Vale só para a saída em LaTeX.
local escapes = {
  ["\\"] = "\\textbackslash{}", ["{"] = "\\{", ["}"] = "\\}", ["_"] = "\\_",
  ["%"] = "\\%", ["#"] = "\\#", ["&"] = "\\&", ["$"] = "\\$",
  ["^"] = "\\^{}", ["~"] = "\\textasciitilde{}",
}

function Code(el)
  if not FORMAT:match("latex") then return nil end
  if not el.text:find("/", 1, true) or el.text:find(" ", 1, true) then return nil end
  local texto = el.text:gsub("[\\{}_%%#&$^~]", escapes)
  texto = texto:gsub("/", "/\\allowbreak{}")
  texto = texto:gsub("\\_", "\\_\\allowbreak{}")
  return pandoc.RawInline("latex", "\\texttt{" .. texto .. "}")
end

-- O parágrafo de Evidências, cheio de caminhos de arquivo, fica alinhado só à esquerda.
function Para(el)
  if not FORMAT:match("latex") then return nil end
  local primeiro = el.content[1]
  if primeiro and primeiro.t == "Strong" and pandoc.utils.stringify(primeiro) == "Evidências:" then
    return { pandoc.RawBlock("latex", "{\\raggedright"), el, pandoc.RawBlock("latex", "\\par}") }
  end
  return nil
end
