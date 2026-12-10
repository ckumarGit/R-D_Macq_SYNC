# 🧪 Test Plan Analysis: CGMDE-47265

## Test Set for Snapshots V3

```yaml
# Smart Analysis Summary
Generated: 2026-03-14 06:56:24
Analysis Type: test_plan
Root Ticket: CGMDE-47265
Total Tickets Analyzed: 11
Hierarchy Depth: 11
Test Plans: 1
Test Cases: 10
```

## 📋 Root Ticket Overview

| Field | Value |
|-------|-------|
| **Key** | `CGMDE-47265` |
| **Status** | **Open** |
| **Priority** | Major |
| **Assignee** | Amarnath Reddy Dhanireddy |
| **Type** | Test Set |
| **Created** | 2025-03-27 18:26 |
| **Updated** | 2025-09-04 15:21 |

## 🧪 Test Plan Statistics

- **Test Cases**: 10
- **Total Coverage**: 10 related tickets

## 📋 Test Cases Overview

| Test Case | Status | Assignee | Summary |
|-----------|--------|----------|----------|
| `CGMDE-47274` | In Analysis | Amarnath Reddy Dhanireddy | [D7] Snapshots [CGMDE-18678 SNAP-TR-R9]: Verify th... |
| `CGMDE-48282` | Open | Amarnath Reddy Dhanireddy | [D7] Snapshots [CGMDE-18678 SNAP-TR-R9]: Verify th... |
| `CGMDE-47278` | Open | Amarnath Reddy Dhanireddy | [D7] Snapshots [CGMDE-18678 SNAP-TR-R9]: Verify th... |
| `CGMDE-48109` | Open | Shobit Gupta | [D7] Snapshots [CGMDE-18685 SNAP-TR-R12]: Verify t... |
| `CGMDE-48288` | Closed | Amarnath Reddy Dhanireddy | [D7] Snapshots [CGMDE-18685 SNAP-TR-R12]: Verify t... |
| `CGMDE-48283` | Open | Amarnath Reddy Dhanireddy | [D7] Snapshots [CGMDE-18678 SNAP-TR-R9]: Verify th... |
| `CGMDE-47277` | Open | Amarnath Reddy Dhanireddy | [D7] Snapshots [CGMDE-18678 SNAP-TR-R9]: Verify th... |
| `CGMDE-47275` | Open | Amarnath Reddy Dhanireddy | [D7] Snapshots [CGMDE-18678 SNAP-TR-R9]: Verify th... |
| `CGMDE-47974` | Open | Manish Agrawal | [D7] Snapshots [CGMDE-18694] [TR 22]: Verify that ... |
| `CGMDE-47276` | Open | Amarnath Reddy Dhanireddy | [D7] Snapshots [CGMDE-18678 SNAP-TR-R9]: Verify th... |

## 📋 Complete Analysis - All Tickets

### 1. CGMDE-47265 - Test Set

**Summary**: Test Set for Snapshots V3

**Status**: Open | **Priority**: Major | **Assignee**: Amarnath Reddy Dhanireddy

---

### 2. CGMDE-47274 - Test

**Summary**: [D7] Snapshots [CGMDE-18678 SNAP-TR-R9]: Verify the snapshots merging for Daily Snapshots when optional precondition = False and all regional snapshots are success

**Status**: In Analysis | **Priority**: Major | **Assignee**: Amarnath Reddy Dhanireddy

**Description**: Happy Path - Verify the snapshots merging for Daily Snapshots when optional precondition = False and all regional snapshots are success

*Precondition:* 
 # New cron workflow is scheduled to run at 4 AM UTC. (can run irrespective of regional/dependent snapshots).
 # Regional/dependent snapshots ...

---

### 3. CGMDE-48282 - Test

**Summary**: [D7] Snapshots [CGMDE-18678 SNAP-TR-R9]: Verify the snapshots merging for Daily Snapshots - One of the regional snapshot is executed after global snapshot execution in the same day for the same business date

**Status**: Open | **Priority**: Major | **Assignee**: Amarnath Reddy Dhanireddy

**Description**: Verify the snapshots merging for Daily Snapshots - One of the regional snapshot is executed after global snapshot execution in the same day for the same business date
 * Set the parameter: Dependent snapshots is completed = False (Default)
 * Some of the regional snapshots are executed with succes...

---

### 4. CGMDE-47278 - Test

**Summary**: [D7] Snapshots [CGMDE-18678 SNAP-TR-R9]: Verify the snapshots merging for Daily Snapshots when optional precondition = True and any one of the regional snapshot is failed

**Status**: Open | **Priority**: Major | **Assignee**: Amarnath Reddy Dhanireddy

**Description**: Verify the snapshots merging for Daily Snapshots when optional precondition = True and any one of the regional snapshot is failed

Precondition:
Set Dependent snapshots is completed = True


---

### 5. CGMDE-48109 - Test

**Summary**: [D7] Snapshots [CGMDE-18685 SNAP-TR-R12]: Verify the snapshots generation from consumer model without DQ jobs done

**Status**: Open | **Priority**: Major | **Assignee**: Shobit Gupta

**Description**: Verify the snapshots generation from consumer model without DQ jobs done

Set DQ jobs mandatory or "business control completed" is false


---

### 6. CGMDE-48288 - Test

**Summary**: [D7] Snapshots [CGMDE-18685 SNAP-TR-R12]: Verify the scenario to filtering out failed snaps as part of the creation of views in the access layer

**Status**: Closed | **Priority**: Major | **Assignee**: Amarnath Reddy Dhanireddy

**Description**: Verify the scenario to filtering out failed snaps as part of the creation of views in the access layer

---

### 7. CGMDE-48283 - Test

**Summary**: [D7] Snapshots [CGMDE-18678 SNAP-TR-R9]: Verify the snapshots merging for Daily Snapshots - One of the regional snapshot is executed after global snapshot execution in the next execution day for the same business date

**Status**: Open | **Priority**: Major | **Assignee**: Amarnath Reddy Dhanireddy

**Description**: Verify the snapshots merging for Daily Snapshots - One of the regional snapshot is executed after global snapshot execution in the next execution day for the same business date

• Set Dependent snapshots is completed = False (Default)
• One of the failed regional snapshots is executed after the s...

---

### 8. CGMDE-47277 - Test

**Summary**: [D7] Snapshots [CGMDE-18678 SNAP-TR-R9]: Verify the snapshots merging for Daily Snapshots when optional precondition = True and all regional snapshots are success

**Status**: Open | **Priority**: Major | **Assignee**: Amarnath Reddy Dhanireddy

**Description**: Verify the snapshots merging for Daily Snapshots when optional precondition = True and all regional snapshots are success

Precondition:
Set Dependent snapshots is completed = True


---

### 9. CGMDE-47275 - Test

**Summary**: [D7] Snapshots [CGMDE-18678 SNAP-TR-R9]: Verify the snapshots merging for Daily Snapshots when optional precondition = False and any one of the regional snapshot is failed/not executed

**Status**: Open | **Priority**: Major | **Assignee**: Amarnath Reddy Dhanireddy

**Description**: Verify the snapshots merging for Daily Snapshots when optional precondition = False and any one of the regional snapshot is failed/not executed

Set Dependent snapshots is completed = False (Default)

Orchestration cron workflow is configured in meta.orchestration_config table to run at specific...

---

### 10. CGMDE-47974 - Test

**Summary**: [D7] Snapshots [CGMDE-18694] [TR 22]: Verify that snapshots are created with all versions of records when latest_version flag is set as 'No' for fortnightly or weekly snapshot.

**Status**: Open | **Priority**: Major | **Assignee**: Manish Agrawal

**Description**: Verify the snapshots are created with all versions of records when latest_version flag is set as 'No' in meta.snapshot_models_config table. This needs to be tested with snapshot for fortnightly or weekly time period.

 

*Precondition:*
1. Set latest_version  = "No" for a snapshot config in   m...

---

### 11. CGMDE-47276 - Test

**Summary**: [D7] Snapshots [CGMDE-18678 SNAP-TR-R9]: Verify the snapshots merging for Daily Snapshots when optional precondition = False and no regional snapshot is success/not executed

**Status**: Open | **Priority**: Major | **Assignee**: Amarnath Reddy Dhanireddy

**Description**: Verify the snapshots merging for Daily Snapshots when optional precondition = False and no regional snapshot is success/not executed

Set Dependent snapshots is completed = False (Default)

---

