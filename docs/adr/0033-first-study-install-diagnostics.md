# 0033. Diagnose a missing first-study tool in the host

## Context

A clean install can report success while the current agent session still
lacks a tool. The extracted marketplace can also remain the launch source
after installation.

## Decision

Add host-specific MCP discovery commands and expected results to the first
study guide. Document the extracted folder dependency and the prerequisite
for users who intentionally set a separate Codex profile directory.

## Alternatives

Telling users to reinstall leaves them without a way to distinguish a
missing server from an agent session that was started before installation.

## Consequences

The researcher can check host discovery before using the account-free
fallback. Codex's enabled status confirms registration. Claude Code's
connected status confirms the connection check.

## Validation

Fresh-profile macOS checks listed Exoverse as connected in Claude Code
and enabled in Codex. The Claude Code listing resolved the command to the
extracted marketplace. Verify that the revised guide appears in the ZIP.

The guide also records the tested upgrade between two local marketplace
paths. Claude Code replaced the source and updated the plugin. Codex
required removal of the old registration before adding the new source.
Both upgraded caches verified a study created under 0.6.7.
