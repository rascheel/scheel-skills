## ADDED Requirements

### Requirement: Only fix denials are patched
In patch mode the skill SHALL add plugs only for denials whose `disposition` is `fix` or absent, and SHALL leave `expected` and `investigate` denials unchanged.

#### Scenario: Expected denial in the results
- **WHEN** the results hold a `fix` denial suggesting `network-bind` and an `expected` `setgroups` denial
- **THEN** only `network-bind` is added
