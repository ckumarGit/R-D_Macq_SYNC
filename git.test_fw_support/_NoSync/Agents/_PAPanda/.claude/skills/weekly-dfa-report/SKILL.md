---
name: weekly-dfa-report
description: Generate professional DFA Squad weekly reports using proven template and guidelines. Use when creating weekly status reports, DFA reporting, or team progress summaries.
disable-model-invocation: false
allowed-tools: Read Write TaskCreate TaskUpdate
---

# Weekly DFA Report Generator

Generate professional DFA Squad weekly reports using proven template and guidelines.

## Usage

```bash
/weekly-dfa-report [week-ending-date]
```

If no date provided, uses the most recent Friday.

## What this skill does

1. **Collects Input**: Prompts for project updates and status information
2. **Applies Template**: Uses proven DFA Squad weekly report format
3. **Enforces Guidelines**: Follows all dos/don'ts from template guidelines
4. **Generates Report**: Creates properly formatted report without To/From/Date header
5. **Saves File**: Auto-saves to standardized location with proper naming

## Key Features

- **Clean Format**: Direct report content without email-style headers
- **Structured Content**: Automation Highlights, Additional Tasks, Week Summary
- **Quality Enforcement**: 
  - No "management" language
  - Technical focus only
  - Quantifiable metrics required
  - Diplomatic tone for challenges
- **Automatic Filing**: Saves as `weekly_report_YYYY-MM-DD.txt` in reports directory

## Template Compliance

Strictly follows the proven weekly report template guidelines:
- ✅ Technical achievements and outcomes focus
- ✅ Specific ticket numbers (CGMDE-xxxxx) for traceability  
- ✅ Team member contributions (Rupesh, Shobit)
- ✅ Quantified progress (percentages, test counts, timelines)
- ❌ No "management support/involvement" language
- ❌ No filler content - only significant updates
- ❌ No standard operational status without meaningful progress

## Example Output Format

```
DFA Squad Weekly Report - Week Ending May 23, 2026

Automation Highlights

[Project Name]
• [Technical achievement with metrics]
• [Current status with ticket reference]
• [Team contribution and progress]

---

Additional / Side tasks:
• [Non-project efforts if applicable]

---

[Single sentence week summary highlighting key patterns]
```

The skill ensures consistent, professional reporting that meets stakeholder expectations while maintaining PA-Panda's collaborative and evidence-based approach.