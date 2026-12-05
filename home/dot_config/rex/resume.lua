-- Programs Rex starts again after a server restart. Agents (claude, codex, opencode)
-- report their own resume command and use Rex's built-in rules; these rules detect
-- programs that don't report. A rule lists every flag it allows, so a command with any
-- other flag, such as `nvim -R` viewers or `ssh -t host cmd`, never comes back.
local M = {}

function M.setup()
	-- A bare `nvim`, as started in a fresh pane.
	rex.set("resume.trust.nvim", { command = { "nvim" }, detect = true })

	-- `nvim FILE` for a file under home. Reopening a file runs nothing, unlike `nvim -S`.
	rex.set("resume.trust.nvim_file", {
		command = { "nvim", rex.match.under(os.getenv("HOME")) },
		detect = true,
	})

	-- An interactive `ssh HOST`. `ssh HOST CMD` has an extra word, so a remote command
	-- is never run again on its own.
	rex.set("resume.trust.ssh", {
		command = { "ssh", rex.match.any },
		flags = { ["-A"] = "keep", ["-p"] = { "keep", values = 1 } },
		detect = true,
	})
end

return M
