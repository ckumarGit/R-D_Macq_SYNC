# 🧪 Test Plan Analysis: CGMDE-63193

## [DILO] Dependency Resolver+Snapshot Enhancements - Test Set

```yaml
# Smart Analysis Summary
Generated: 2026-03-14 06:56:35
Analysis Type: test_plan
Root Ticket: CGMDE-63193
Total Tickets Analyzed: 8
Hierarchy Depth: 8
Test Plans: 1
Test Cases: 7
```

## 📋 Root Ticket Overview

| Field | Value |
|-------|-------|
| **Key** | `CGMDE-63193` |
| **Status** | **Closed** |
| **Priority** | Major |
| **Assignee** | Amarnath Reddy Dhanireddy |
| **Type** | Test Set |
| **Created** | 2025-09-09 15:43 |
| **Updated** | 2025-12-15 17:05 |

### Description

Please refer to the attached test cases.

## 🧪 Test Plan Statistics

- **Test Cases**: 7
- **Total Coverage**: 7 related tickets

## 📋 Test Cases Overview

| Test Case | Status | Assignee | Summary |
|-----------|--------|----------|----------|
| `CGMDE-64391` | Open | Amarnath Reddy Dhanireddy | [Positive] | [MTS Ref Data Snapshot_v1] | Validate... |
| `CGMDE-64395` | Open | Amarnath Reddy Dhanireddy | [MTS Ref Data Snapshot_v1] | Validate the behavior... |
| `CGMDE-64393` | Open | Amarnath Reddy Dhanireddy | [MTS Ref Data Snapshot_v1] | Validate that the wor... |
| `CGMDE-64390` | Open | Amarnath Reddy Dhanireddy | [Positive] | [MTS Ref Data Snapshot_v1] | Happy Pa... |
| `CGMDE-64392` | Open | Amarnath Reddy Dhanireddy | [MTS Ref Data Snapshot_v1] | Validate Workflow Beh... |
| `CGMDE-64396` | Open | Amarnath Reddy Dhanireddy | [Negative] | [MTS Ref Data Snapshot_v1] | Validate... |
| `CGMDE-64397` | Open | Amarnath Reddy Dhanireddy | [Positive] | [MTS Ref Data Snapshot_v1] | Validate... |

## 📋 Complete Analysis - All Tickets

### 1. CGMDE-63193 - Test Set

**Summary**: [DILO] Dependency Resolver+Snapshot Enhancements - Test Set

**Status**: Closed | **Priority**: Major | **Assignee**: Amarnath Reddy Dhanireddy

**Description**: Please refer to the attached test cases.

---

### 2. CGMDE-64391 - Test

**Summary**: [Positive] | [MTS Ref Data Snapshot_v1] | Validate that the MTS Ref Data Snapshot Service skips tables which are missing configurations, logs a warning, and processes the remaining tables successfully , exiting with a success status

**Status**: Open | **Priority**: Major | **Assignee**: Amarnath Reddy Dhanireddy

**Description**: The purpose of this test case is to validate the workflow's behavior when a table listed in the metadata snapshot file is missing a corresponding configuration in the meta.snapshots_config or meta.snapshot_models_config tables. The test ensures that:

The workflow identifies the missing configurat...

---

### 3. CGMDE-64395 - Test

**Summary**: [MTS Ref Data Snapshot_v1] | Validate the behavior of the MTS Ref Data Snapshot Service when processing an existing mts_ref_data_snapshot_id, logs appropriate messages, and exits with a success status

**Status**: Open | **Priority**: Major | **Assignee**: Amarnath Reddy Dhanireddy

**Description**: The purpose of this test case is to validate the behavior of the MTS Ref Data Snapshot Service when it processes the existing mts_ref_data_snapshot_id


The test ensures that:

The service retrieves the mts_ref_data_snapshot_id from the context table.
The service checks the mts_refdata_snapsho...

---

### 4. CGMDE-64393 - Test

**Summary**: [MTS Ref Data Snapshot_v1] | Validate that the workflow fails entirely when snapshot creation fails for one or more tables, logs detailed errors, and exits with a failed status.

**Status**: Open | **Priority**: Major | **Assignee**: Amarnath Reddy Dhanireddy

**Description**: The purpose of this test case is to validate the error-handling mechanism of the MTS Ref Data Snapshot Service when snapshot creation fails for one or more tables in the metadata snapshot file. The test ensures that:

The workflow identifies the snapshot creation failures.
The workflow does not r...

---

### 5. CGMDE-64390 - Test

**Summary**: [Positive] | [MTS Ref Data Snapshot_v1] | Happy Path - Validates the functionality of the MTS Ref Data Snapshot Service and the associated orchestration workflow

**Status**: Open | **Priority**: Major | **Assignee**: Amarnath Reddy Dhanireddy

**Description**: The purpose of this test case is to verify the end-to-end functionality of the MTS Ref Data Snapshot Service. The test ensures that:
1.    The metadata snapshot file is ingested successfully.
2.    The orchestration system detects the file ingestion and triggers the Argo workflow.
3.    The Argo ...

---

### 6. CGMDE-64392 - Test

**Summary**: [MTS Ref Data Snapshot_v1] | Validate Workflow Behavior When Metadata Snapshot File Contains Fewer Tables Than Mentioned in Configuration

**Status**: Open | **Priority**: Major | **Assignee**: Amarnath Reddy Dhanireddy

**Description**: The purpose of this test case is to validate the end-to-end functionality of the MTS Ref Data Snapshot Service when the metadata snapshot file does not include all the tables configured in the meta.snapshots_config table. The test ensures that:

The workflow skips the missing tables and continues ...

---

### 7. CGMDE-64396 - Test

**Summary**: [Negative] | [MTS Ref Data Snapshot_v1] | Validate workflow error handling for time_period column in Metadata Snapshot content file when it is NULL, invalid, or missing, ensuring proper failure and error logging.

**Status**: Open | **Priority**: Major | **Assignee**: Amarnath Reddy Dhanireddy

**Description**: The purpose of this test case is to validate the error-handling mechanism of the workflow when the time_period column in the meta.snapshot_manifest table is:

NULL.
Contains an invalid format (e.g., malformed timestamp).
Missing entirely.

The test ensures that:
The workflow fails gracefully ...

---

### 8. CGMDE-64397 - Test

**Summary**: [Positive] | [MTS Ref Data Snapshot_v1] | Validate that the system creates multiple snapshots for the same business date with different snapshot IDs, processing them independently with correct time_period and snapshot_label.

**Status**: Open | **Priority**: Major | **Assignee**: Amarnath Reddy Dhanireddy

**Description**: This test case ensures that the system can create multiple snapshots (at least two) for the same business date but with different snapshotID values. It verifies that the snapshots are processed independently and that the time_period and snapshot_label are correctly generated for each snapshot.

 ...

---

