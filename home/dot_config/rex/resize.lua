-- Resize mode: leader then r enters it, then hjkl or the arrows resize the focused pane
-- until Escape or Enter. Unlike the one-shot leader mode, the keys repeat.
local navigation = dofile(os.getenv("HOME") .. "/.config/keymaps/navigation.lua")

local M = {}

-- Shift steps this many cells; the docs' example size.
local BIG_STEP = 15

function M.setup()
	-- Exclusive, so a key meant for resizing never types into the terminal.
	rex.mode("resize", { exclusive = true })
	rex.bind("leader/r", "client.mode.enter", { name = "resize" })

	for _, nav in ipairs(navigation) do
		for _, key in ipairs({ nav.key, nav.direction }) do
			rex.bind("resize/" .. key, "pane.resize", { direction = nav.direction })
			rex.bind("resize/shift+" .. key, "pane.resize", { direction = nav.direction, amount = BIG_STEP })
		end
	end

	rex.bind("resize/=", "pane.balance")
	rex.bind("resize/enter", "client.mode.exit")
end

return M
