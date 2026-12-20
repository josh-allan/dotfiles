local navigation = dofile(os.getenv("HOME") .. "/.config/keymaps/navigation.lua")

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
	{ "ctrl+b>h", "pane.focus", { direction = "left" } },
	{ "ctrl+alt+h", "pane.focus", { direction = "left" } },
	{ "ctrl+b>j", "pane.focus", { direction = "down" } },
	{ "ctrl+alt+j", "pane.focus", { direction = "down" } },
	{ "ctrl+b>k", "pane.focus", { direction = "up" } },
	{ "ctrl+alt+k", "pane.focus", { direction = "up" } },
	{ "ctrl+b>l", "pane.focus", { direction = "right" } },
	{ "ctrl+alt+l", "pane.focus", { direction = "right" } },
	{ "ctrl+b>c", "client.tab.new" },
	{ "ctrl+alt+c", "client.tab.new" },
	{ "ctrl+b>v", "pane.split", { direction = "right" } },
	{ "ctrl+alt+d", "pane.split", { direction = "right" } },
	{ "ctrl+b>-", "pane.split", { direction = "down" } },
	{ "ctrl+alt+shift+d", "pane.split", { direction = "down" } },
	{ "ctrl+b>f", "pane.float" },
	{ "ctrl+b>a", "pane.split", { direction = "auto" } },
	{ "ctrl+b>z", "pane.zoom" },
	{ "ctrl+alt+z", "pane.zoom" },
	{ "ctrl+;", "pane.zoom" },
	{ "cmd+;", "pane.zoom" },
	{ "cmd+'", "pane.float" },
	{ "cmd+s", "client.sidebar.toggle" },
	{ "ctrl+b>n", "client.tab.next" },
	{ "ctrl+alt+n", "client.tab.next" },
	{ "ctrl+tab", "client.tab.next" },
	{ "ctrl+b>p", "client.tab.previous" },
	{ "ctrl+alt+b", "client.tab.previous" },
	{ "ctrl+shift+tab", "client.tab.previous" },
	{ "ctrl+b>shift+n", "session.next" },
	{ "ctrl+b>shift+p", "session.previous" },
	{ "ctrl+b>s", "session.switch" },
	{ "ctrl+alt+[", "session.previous" },
	{ "ctrl+alt+]", "session.next" },
	{ "ctrl+b>ctrl+b", "pane.send_key", { key = "ctrl+b" } },
	{ "shift+cmd+enter", "pane.split", { direction = "auto" } },
	{ "alt+\\", "pane.split", { direction = "right" } },
	{ "alt+-", "pane.split", { direction = "down" } },
	{ "ctrl+b>'", "scratch_shell" },
	{ "ctrl+b>g", "lazygit_float" },
	{ "ctrl+b>[", "scrollback_float" },
	{ "ctrl+b>e", "files_float" },
	{ "ctrl+b>u", "attention_next" },
	{ "ctrl+b>shift+u", "attention_previous" },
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
	table.insert(bindings, { "ctrl+b>shift+" .. binding.key, "pane.move." .. binding.direction })
end

return bindings
