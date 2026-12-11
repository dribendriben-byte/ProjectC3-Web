# v0.35.4 core combat candidate — server phase 1

- Race/class base attributes and physical/magical attack, defense, accuracy, evasion, crit chance, attack/cast speed.
- Server-only weapon/armor grade and enchant bonuses. Default is NG +0, not an import of the client inventory.
- Server generates hit and critical rolls; uses class/weapon range and computed global cooldown.
- Preserves consent, party, duel, safe-zone, karma, recovery and PvE snapshots.
- Temporary alpha formulas; the 100 HP PvP sandbox remains.
- NOT production ready: integrate a server-authoritative inventory, item ownership and equip/enchant transactions before enabling real gear; unify legacy RPC rules or isolate matchmaking; validate positions and line of sight; add client UI and unified PvE math; actual multiplayer tests. Do not deploy this candidate to live DB yet.
