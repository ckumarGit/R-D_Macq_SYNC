# Weekly Report Template - DFA Squad

## Template Usage Instructions
This template should be used for generating weekly reports. Follow the guidelines below for consistent, professional reporting.

## Weekly Report Guidelines

### Format Structure
- Subject line (above greeting, flush-left): `DF Squad Weekly Report - Week Ending [Date]`
- Email-style opening: `Hi Navid,` (flush-left, no indentation)
- Intro line after greeting: `DF weekly highlights for your quick reference:` (flush-left, no indentation)
- Main section heading: `DFA Automation Highlights`
- All content below `Hi Navid,` is indented by 2 spaces (subject, section heading, project names, separators, summary, sign-off)
- Bullet items are indented one further level (4 spaces total) so they sit nested under their project / section heading
- Bullets use `-` (hyphen), not `•`
- `---` separators only before `Additional / Side tasks:` and before `Week summary:` lines
- Sign-off: `Regards,` followed by `Chai.` on its own line
- Main sections: DFA Automation Highlights, Additional/Side Tasks (optional), Week Summary

### Content Style
- **Automation Highlights** with bullet points per active project
- Use heading format `[Project Name] highlights:` (not `[Project Name] (Regression)` or similar)
- **Highlights-focused bullets**: group related facts into flowing sentences by theme — lead with the positive outcome, then explain context or path to get there. Avoid one-liner-per-action fragmentation.
- Each bullet should carry meaningful weight; merge related actions into a single sentence rather than splitting them across multiple bullets
- Focus on concrete achievements and current status
- Include specific ticket numbers (CGMDATAT-xxxxx) for traceability (Note: project migrated from CGMDE to CGMDATAT on Jira Cloud)
- Mention team member contributions where relevant (Rupesh, Shobit)
- Quantify progress where possible (percentages, test counts, timelines)
- **Highlights = delivered technical outcomes only**: reserve project highlight bullets for concrete, delivered work (fixes, features, merges). Forward-looking or strategic items — proposals, "future style" discussions, process conversations, "more connects needed" — belong under Additional / Side tasks, even when they were raised during that project's own session (e.g. a showcase).

### Tone
- Professional, concise, factual reporting
- Diplomatic language for challenges (e.g., "extended timeline" rather than "delayed")
- Emphasis on technical progress and framework development
- Balance between achievements and realistic status updates
- **CRITICAL**: Never use phrases like "management support" or "management involvement" - focus on technical achievements and outcomes only
- **AVOID FILLER**: Only include projects with significant updates - omit projects with no meaningful progress or standard operational status
- **ENVIRONMENT ACCURACY**: Never use "production" or "prod" when describing merges or deployments. DF merges only reach non-prod environments. Use "merged to helm-apps", "merged to non", or simply "merged" — never "merged to production" or "deployed to production".
- **TEAM VOICE**: Write from the squad's perspective, not Chai's personal activity log. Report what the team/squad achieved, not what Chai did. Avoid first-person framing or phrasing that implies a single person's actions (e.g., "feedback provided to Rupesh", "code reviewed by Chai"). Use squad-level, outcome-focused language (e.g., "CGMDATAT-3525 parallel execution design reviewed and feedback provided", "CGMDATAT-2811 parallel skeleton completed with CM changes"). Do not name individuals — keep attribution at squad level.

---

## Report Template Structure (Plain Text Format)

DF Squad Weekly Report - Week Ending [DATE]

Hi Navid,

DF weekly highlights for your quick reference:

  DFA Automation Highlights

  [Project Name] highlights:
    - [Lead with the positive outcome; include quantifiable metrics and ticket refs where relevant.]
    - [Group related facts — e.g. root cause + resolution — into one sentence rather than splitting across bullets.]
    - [Knowledge capture, tooling, or process improvements tied to this project.]
    - [Deployment or next-step status, noting parallel activities and team members where relevant.]

  ---
  Additional / Side tasks:
    - [Any efforts or tasks not belonging to main projects]
    - [Holiday impacts, resource constraints, or operational notes]

  ---
  Week summary: [single-sentence summary highlighting key themes or patterns]

  Regards,
  Chai.

## Automation Instructions

When generating weekly reports:

1. **Input-Based Generation**: Use input provided by Chai for project details and status
2. **Next Focus Section**: Optional - only include if:
   - Chai specifically provides next week priorities, OR
   - Clear patterns from previous week indicate logical next steps
   - Otherwise skip this section entirely
3. **Project Organization**:
   - Main projects under "Automation Highlights"
   - Non-project efforts under "Additional / Side tasks"
4. **File Naming**: Use format `weekly_report_YYYY-MM-DD.txt` where date is the **Friday** ending the week. Always verify the day of week computationally — never assume. If today is not Friday, find the most recent past Friday (not Saturday or any other day).
5. **Save Location**: Save completed report to ~/Documents/Resources/Agents/_PAPanda/reports/

## Template Last Updated
September 21, 2026