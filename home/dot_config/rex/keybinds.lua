local navigation = dofile(os.getenv("HOME") .. "/.config/keymaps/navigation.lua")

-- The leader enters a one-shot "leader" mode, so Rex shows its full key hints panel at
-- once (a key sequence shows only a collapsed hint). A cmd key costs no terminal key.
-- Exclusive: a key the mode does not bind is dropped instead of typed into the pane.
-- macOS's Spotlight shortcut must be off for Rex to receive cmd+space.
local LEADER = "cmd+space"
rex.mode("leader", { exclusive = true })

local function is_neovim(process)
	return process.name == "nvim"
		or process.argv0 == "nvim"
		or (process.path and process.path:match("/nvim$") ~= nil)
end

local function focus_or_pass(direction)
	return function(ctx)
		local process, process_error = rex.block.call("com.superlogical.terminal", "process", {
			block_id = ctx.block_id,
		})
		if process_error or not process or not process.foreground then
			return false
		end
		if is_neovim(process.foreground) then
			return false
		end

		local _, focus_error = rex.session.focus_direction({
			session_id = ctx.session_id,
			direction = direction,
			wrap = false,
		})
		return focus_error == nil
	end
end

local bindings = {
	{ LEADER, "client.mode.enter", { name = "leader", once = true } },
	{ "leader/h", "pane.focus", { direction = "left" } },
	{ "ctrl+alt+h", "pane.focus", { direction = "left" } },
	{ "leader/j", "pane.focus", { direction = "down" } },
	{ "ctrl+alt+j", "pane.focus", { direction = "down" } },
	{ "leader/k", "pane.focus", { direction = "up" } },
	{ "ctrl+alt+k", "pane.focus", { direction = "up" } },
	{ "leader/l", "pane.focus", { direction = "right" } },
	{ "ctrl+alt+l", "pane.focus", { direction = "right" } },
	{ "leader/c", "client.tab.new" },
	{ "ctrl+alt+c", "client.tab.new" },
	{ "leader/v", "pane.split", { direction = "right" } },
	{ "ctrl+alt+d", "pane.split", { direction = "right" } },
	{ "leader/-", "pane.split", { direction = "down" } },
	{ "ctrl+alt+shift+d", "pane.split", { direction = "down" } },
	{ "leader/f", "pane.float" },
	{ "leader/a", "pane.split", { direction = "auto" } },
	{ "leader/z", "pane.zoom" },
	{ "ctrl+alt+z", "pane.zoom" },
	{ "ctrl+;", "pane.zoom" },
	{ "cmd+;", "pane.zoom" },
	{ "cmd+'", "pane.float" },
	{ "cmd+s", "client.sidebar.toggle" },
	{ "leader/n", "client.tab.next" },
	{ "ctrl+alt+n", "client.tab.next" },
	{ "ctrl+tab", "client.tab.next" },
	{ "leader/p", "client.tab.previous" },
	{ "ctrl+alt+b", "client.tab.previous" },
	{ "ctrl+shift+tab", "client.tab.previous" },
	{ "leader/shift+n", "session.next" },
	{ "leader/shift+p", "session.previous" },
	{ "leader/s", "session.switch" },
	{ "ctrl+alt+[", "session.previous" },
	{ "ctrl+alt+]", "session.next" },
	{ "shift+cmd+enter", "pane.split", { direction = "auto" } },
	{ "alt+\\", "pane.split", { direction = "right" } },
	{ "alt+-", "pane.split", { direction = "down" } },
	{ "leader/'", "scratch_shell" },
	{ "leader/g", "lazygit_float" },
	{ "leader/[", "scrollback_float" },
	{ "leader/e", "files_float" },
	{ "leader/u", "attention_next" },
	{ "leader/shift+u", "attention_previous" },
}

-- The switcher, palette and activity lists open with the caret in their filter, so bare
-- j/k would type; ctrl+j/k move the highlight instead.
for _, mode in ipairs({ "switcher", "palette", "activity" }) do
	table.insert(bindings, { mode .. "/ctrl+j", "client.list.next" })
	table.insert(bindings, { mode .. "/ctrl+k", "client.list.previous" })
end

for _, binding in ipairs(navigation) do
	table.insert(bindings, { "cmd+" .. binding.key, focus_or_pass(binding.direction) })
	table.insert(bindings, { "ctrl+alt+" .. binding.direction, "pane.move", { direction = binding.direction } })
	table.insert(bindings, { "leader/shift+" .. binding.key, "pane.move." .. binding.direction })
end

return bindings
