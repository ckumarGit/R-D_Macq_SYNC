
Jira Sprint Creation (Jira Token):
    ATATT3xFfGF0lJJeMTzLM2eDtLkExtPWFC6_nxazBBvpPHbzNgMqo5IVap5XFW0mhtbEBtNIGwanFUx89UGRGXFPLKIk8j1XyJItTidViljZ9X_2V4exy1Hzd-2EjtljQ93i5EDLGImB-PcKoNvj1sJaVKgULDOW3NlSa5DocvwNl2apme4jPGI=AB2D2622


Week-20Jul:
    CLS reboot; 10/20, 7/20, 5/20 failues after fixing issues.
    CLS has mixed issues: 1. Major platform delay issue. 2. False positive fixed. 3. Old failures.
    CLS Joint investigation with Noella to conclude platform delay issue. On 22Jul2026.
    CLS handle raise condition in skip when occure.
    CLS is resumed in regression with 13/13 TC pass.
    Cronwf is converted to helm format.
    A new Workflow is created to run CLS with user-inputted TC list. This is to avoid running all TC in regression and save time, on demand basis.
    RLS 10/14 pass in regression, skill investigation and book keeping. Rerun passed with 14/14
    RLS 1/14; rerun passed with 14/14. Issue due to platform delay in applying policies.
    PR was pulled back by Dev and WF in monitoring for weekend execution. PR will be redeployed on 27Jul2026 by Dev.

Week-27Jul:
    CLS 1x Test case failed in regression due to RLS policy delay. Rerun passed with 13/13 TC pass.
    Fixed 2x Test cases CGMDE39596, CGMDE39001
    CLS 15/15 Pass code merged to test-tools. Conversion to helm apps in Progress with Rupesh to deploy in everest-helm-apps.
    CLS project knowledge is committed to test-tools with all latest fixes and known issues. This will help future investigation and regression.
    CLS deployed to everest-helm-apps and regression is in progress.
    Retro of CLS , RLS and Snapshot to replay.

Week 3rd Aug:
    Short week in Sydney due to Bank holiday.
    Regression monthly meeting postponed to next week to retrospec July execution.
    RLS backlog defects are manually validated w.r.t the root cause and fix suggested by AI.
    WIP with 90% completed for Snapshot config-map to be updated to update the scheduled_timeout value each time the corresponding TC is executed.
    CLS config-monitoring is rebaselined with latest configurations.
    CLS Failures in TC-CGMDE40582,CGMDE38981 and defect. is raised for enhacement in AR_Verify_Rls_Access to poll PG_CATALOG.SVV_RLS_ATTACHED_POLICY 

Week 10th Aug:
    Retro of CLS reboot journey to enable CLS in regression with 15/15 TC pass with reduced PODs and stable version.
    Had continuation of investigation skill related meeting and MoM were to have a new skill with just main again and no QA agent. Skill will be specific to a project containing presise prompt and project specific knowledge embeded in it.
        Skill need to raise Jira defect with it's first best analysis and human will analyse if it's correct or not. If not, human will do further investigation on why the skill couldn't provide the correct answer and record the reason
        classifying into groups like: 1. Context missing, 2. Context is too much, 3. Prompt is not precise, etc.
        Aim of this skill is targeted: When a regression WF fails, the skill wil be able to provide the root cause and raise defect. Providing the potential fix is not in the scope of this skill.
    CLS code enhancement PR for checking the RLS policy attachment is reviewed and feedback is shared.
    Feedback from CLS defects Retro is encorporated to defects are grouped into buckets. A continuation meeting is book for tomorrow (i.e., 13th Aug).
    New Code is reviewed and merged. Regression is in progress with 15/15 TC pass.
    IGD test scripts are in review stage to analyse and commit to the everest-helm-apps. Current TC scripts are developed for quick delivery which is not linter checked and adhere to test framework standards. Hence, a review is required to ensure the scripts are in line with the test framework standards and can be committed to everest-helm-apps.
    

Week 17th Aug (Monday):
    Regression monthly meeting held to retrospec August execution.
    CLS regression Raise defect for [{"test_case_id": "CGMDE38981", "status": "FAIL"}, {"test_case_id": "CGMDE40582", "status": "FAIL"}].
    RLS regression workflow is in progress to enable parallel test case execution without interdependencies, while modularising the code and reusing library modules.
    RLS minor bug was fixed to handle empty DataFrame scenarios without duplicated logic performing the same task.
    RLS Parallel execution goal is split into small goals and story tickets are created.
    Mapping of RLS test configuration tables with switch from test plan based selection to test case base selection is completed. This will help in parallel execution of test cases without interdependencies.
    Coveretion to POD logs collection code from CLS project to a generic re-usable module is in progress. This will help in collecting POD logs for any project without duplicating the code.
    Creation of generic Polling logic module to be used by any project is in progress. This will help in polling for any condition without duplicating the code.
    
Week 24th Aug:
    Short Week for Chai. On sick leave on Monday.
    CLS TC 40582 failed consistently in past 3 days. Debug and raised defect. Defect 3590 is raised as it's a new pattern observed, in which TCs are failing as user is not able to access the records even when policy is created and attached.
    25th Chai Updates:
        Debugged CLS TC 40582 and raised defect 3590 for new issue. (Old Issue policy not attached in time, new issue user not able to access records even when policy is attached as there is delay in policy being taking effect)
        Had call with Noella, Komal, Poonam and Jim to demo what is developed in past for TC Generation using AI.
        Code review for CGMDATAT-3531 and feedback to Rupesh for changes.
    26th Chai Updates:
        Failures in RLS and CLS regression, liked to existing issues. Jira cleanup with Noella and Manish.
        PR review with Rupesh for CGMDATAT-3531 w.r.t the feedback provided on 25th Aug. More work needed to merge the code. Feedback shared with Rupesh.
        Next tickets for Rupesh explained to Rupesh.
    27th Chai Updates:
        CGMDE38981 intermittently failure analyse w.r.t to the initial analysis from Manish. Failure reason is identified and evidence is gathered. Actual cause is with platform delay in applying the RLS policy. Defect CGMDATAT-3503 is updated with the new findings and evidence.
        PR reviewed and merged for CGMDATAT-3531.
        Third round of walk through of CGMDATAT-3530 with Malkit to clarify doubts and set clear expectation and definition of done.
        Agreed to setup a debug workflow for CLS which is skip cleanup process, for later debuging once execution is completed.
    28th Chai Updates:
        Had continuation call with Noella, Komal, Poonam and Jim to demo what is developed in past for TC Generation using AI. More to be discussed next week.
        Debug WF is setup for CLS.

Week 31st Aug:
    31st Aug Chai Updates:
        Add additional pooling for CLS to handle failed TCs. Test the fix and merged to helm-apps along with logging user details.
        Review and feedback of ticket 3525 for RLS parallel execution. Feedback shared with Rupesh.
    1st Sep Chai Updates:
        Work on RLS 2811 to draft new skellition for parrallel execution
        Jira cleanup with Noella
        Continuation meeting for TC generation skill.
        Code review and feedback with Rupesh.
    2nd Sep Chai Updates:
        Regression Monthly report generation.
        RLS 2811 Continuation.
        Malkith Code review.
        Rupesh Connect for code review.
    3rd Sep Chai Updates:
        RLS 2811 WFT is ready with basic CM changes to execute TCs in parrallel.
        Backlog grooming with Navid.
    4th Sep Chai Updates:
        CEO Connect (no need mention in weekly updates)
        Team weekly standup (no need mention in weekly updates)
        Rupesh Code review.
        Malkith Code review.
        Next ticket for Rupesh and Malkith.

Week 7th Sep:
    7th Sep Chai Updates:
        Smart Cleanup Module, start of development.
        Debugging of df_db modularisation and establish further context for next ticket for Rupesh.
    8th Sep Chai Updates:
        Continuation of Smart Cleanup Module development.
        Review and code merge of Malkit and Rupesh code.
    9th Sep Chai Updates:
        Integration testing and code merge for Smart Cleanup Module development.
    10th Sep Chai Updates:
        Integration of polling module in new rls wf.
    11th Sep Chai Updates:
        Jira story creations and planning meeting with Navid.
        RLS E2E testing of all regression TCs and baseline config-monitor.

Week 14th Sep:
    14th Sep Chai Updates:
        Bug fixed in smart cleanup and assertion for TC CGMDE33305 by removing the dependency on CGMDE33704 and converting the assertion code without hardcoding TC IDs.
        Everest pluging exploration.
    15th Sep Chai Updates:
        Creation of Superset Dashboard for Regone.
        Initial connect for RLS showcase to Jim and discuss on future style of test case development.
            As a future style, execution of DML queries need to be converted on isolated workflows which then be wrrapped in to robot keywords or python modues for better modularity input for AI along with detailed TC descriptions and steps with clean expectation out the the test case and then allow the AI to develop the test cause using LLM and iterate the execution to fix the bugs and get the AI verified test outcome which then be validated by human and signed off.
            More Connects needed to break the future style into actionable steps and gather feedback from the team.
        Connect with Rupesh for assertion code modulisation with polling logic. Corrections needed, feedback provided.
    16th Sep Chai Updates:
        Plugin debug skill design to plugin DFone workflows to debug Regone TC failures.
        Code review of assertion modulisation and debug of one TC failure.
    17th Sep Chai Updates:
        Continuation of plugin debug skill design.
        Further code review and debugging of assertion modulisation.
    18th Sep Chai Updates:
        Continuation of plugin debug skill design enhancement and implementation.
        Assertion module code review with usage in RLS and code merge.

Week 21st Sep:
    21st Sep Chai Updates:
        Continuation of plugin debug skill implementation and testing.
    22nd Sep Chai Updates:
        Continuation of plugin debug (renamed to regone-multi-debug) skill implementation and testing.
        Sync with Noella for integration of regone-multi-debug skill to regone product (parent skill as delivery).
    23nd Sep Chai Updates:
        Continuation of regone-multi-debug skill implementation and testing.
    24th Sep Chai Updates:
        Integration testing of regone-multi-debug skill and code merged.
    25th Sep Chai Updates:
        Post-integration testing and UI bugs fixed in regone-test.
        Switching to new Platform tasks. For the coming weeks DF updates will be intermittent. Focus on Docker image check-points to avoid using old images and new framework for testing new images. Followed by CLS view creation optimisation.

Week 12th Oct:
    Completed the task of blocking usage of old images once a new image is build with fix of vulnarabilities identified. This include desing and walkthrogh and implementation and deployment.
    Started CLS optimisation, which include multiple stack holders communication and analysing the desing of proposed optimisation and current implementation. Design and propose of remediation process during recreation of views in multiple layers. Test all changes in non-production environment and drive the delta changes to push the code all the way to production.
    