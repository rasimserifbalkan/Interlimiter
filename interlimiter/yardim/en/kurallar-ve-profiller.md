# Rules and profiles

## The Rules page

Every limit and block you have set is listed on the **Rules** page. You can edit them,
remove them one by one, or remove all of them.

Rules are stored in `%ProgramData%\Interlimiter\kurallar.json` and restored at startup.

## Profiles (Pro)

A profile is a **named copy** of your rules as they are right now. You can build sets
like "Game mode" or "Meeting mode" and switch with one click.

- **Save as profile:** all current rules are stored under that name.
- **Apply:** your rules are replaced with the ones in the profile. Because unsaved
  changes would be lost, you are asked to confirm first.

A profile is a **snapshot**: if you change a rule after applying a profile, the profile
does not change. Save the profile again to keep the change.
