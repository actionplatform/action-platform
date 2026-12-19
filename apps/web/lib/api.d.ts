export interface paths {
    "/api/auth/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["status_api_auth_status_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/sign-up": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["sign_up_api_auth_sign_up_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/sign-in": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["sign_in_api_auth_sign_in_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/sign-out": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["sign_out_api_auth_sign_out_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/session": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["session_api_auth_session_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/session/organization": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["set_active_organization_api_auth_session_organization_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/sessions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["sessions_api_auth_sessions_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/sessions/{id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["revoke_session_api_auth_sessions__id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/password/forgot": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["forgot_api_auth_password_forgot_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/password/reset": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["reset_api_auth_password_reset_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/password/change": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["change_api_auth_password_change_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/google/start": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["start_api_auth_google_start_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/google/callback": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["callback_api_auth_google_callback_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/organizations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["create_organization_api_auth_organizations_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/members": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["add_member_api_auth_members_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/invitations/{id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["open_invitation_api_auth_invitations__id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/invitations/{id}/accept": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["accept_invitation_api_auth_invitations__id__accept_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/invitations/{id}/verify": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["verify_login_api_auth_invitations__id__verify_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/invitations/{id}/verify/callback": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["verify_login_callback_api_auth_invitations__id__verify_callback_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/device/code": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["device_code_api_auth_device_code_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/device/token": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["device_token_api_auth_device_token_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/device": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["device_request_api_auth_device_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/device/approve": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["device_approve_api_auth_device_approve_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/device/deny": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["device_deny_api_auth_device_deny_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/tokens": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["tokens_api_auth_tokens_get"];
        put?: never;
        post: operations["issue_token_api_auth_tokens_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/tokens/{id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["revoke_token_api_auth_tokens__id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/auth/tokens/verify": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["verify_token_api_auth_tokens_verify_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["me_api_v1_me_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/access": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["access_api_v1_access_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/organizations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["organizations_api_v1_organizations_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teams": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["teams_api_v1_teams_get"];
        put?: never;
        post: operations["create_team_api_v1_teams_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/members": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["members_api_v1_members_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teams/{team_id}/members": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["add_member_to_team_api_v1_teams__team_id__members_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/teams/{team_id}/members/{user_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put: operations["set_team_member_role_api_v1_teams__team_id__members__user_id__put"];
        post?: never;
        delete: operations["remove_team_member_api_v1_teams__team_id__members__user_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/members/{user_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["remove_member_api_v1_members__user_id__delete"];
        options?: never;
        head?: never;
        patch: operations["update_member_api_v1_members__user_id__patch"];
        trace?: never;
    };
    "/api/v1/teams/{team_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put: operations["update_team_api_v1_teams__team_id__put"];
        post?: never;
        delete: operations["delete_team_api_v1_teams__team_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/organization/leave": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["leave_organization_api_v1_organization_leave_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/invitations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["invitations_api_v1_invitations_get"];
        put?: never;
        post: operations["invite_api_v1_invitations_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/invitations/{id}/resend": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["resend_invitation_api_v1_invitations__id__resend_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/invitations/{id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["cancel_invitation_api_v1_invitations__id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/audit-events": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["audit_events_api_v1_audit_events_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/organization": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch: operations["rename_organization_api_v1_organization_patch"];
        trace?: never;
    };
    "/api/v1/settings/git-author": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["git_author_api_v1_settings_git_author_get"];
        put: operations["set_git_author_api_v1_settings_git_author_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/settings/back-merge": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["back_merge_mode_api_v1_settings_back_merge_get"];
        put: operations["set_back_merge_mode_api_v1_settings_back_merge_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/settings/timezone": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["timezone_api_v1_settings_timezone_get"];
        put: operations["set_timezone_api_v1_settings_timezone_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/organizations/{organization_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["delete_organization_api_v1_organizations__organization_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/settings/ai": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["ai_settings_api_v1_settings_ai_get"];
        put: operations["set_ai_settings_api_v1_settings_ai_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/settings/ai/key": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["remove_ai_key_api_v1_settings_ai_key_delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ai/{task}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["start_ai_task_api_v1_projects__project_id__apps__app_id__ai__task__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ai/jobs/{job_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["ai_task_job_api_v1_projects__project_id__apps__app_id__ai_jobs__job_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/template-sources": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["template_sources_api_v1_template_sources_get"];
        put?: never;
        post: operations["add_template_source_api_v1_template_sources_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/template-sources/{id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["remove_template_source_api_v1_template_sources__id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hosts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["hosts_api_v1_hosts_get"];
        put?: never;
        post: operations["add_host_api_v1_hosts_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hosts/{host_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["remove_host_api_v1_hosts__host_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hosts/{host_id}/token": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put: operations["rotate_host_token_api_v1_hosts__host_id__token_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hosts/{host_id}/owner": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put: operations["set_host_owner_api_v1_hosts__host_id__owner_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hosts/{host_id}/access": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["host_access_api_v1_hosts__host_id__access_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/webhooks/github-app": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["receive_app_api_v1_webhooks_github_app_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/webhooks/{host_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["receive_api_v1_webhooks__host_id__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hosts/{host_id}/webhook": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["webhook_api_v1_hosts__host_id__webhook_get"];
        put?: never;
        post: operations["rotate_webhook_api_v1_hosts__host_id__webhook_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/oauth/apps/github/webhook": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_webhook_api_v1_oauth_apps_github_webhook_get"];
        put?: never;
        post: operations["rotate_app_webhook_api_v1_oauth_apps_github_webhook_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/ci-hosts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["ci_hosts_api_v1_ci_hosts_get"];
        put?: never;
        post: operations["add_ci_host_api_v1_ci_hosts_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/ci-hosts/{host_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["remove_ci_host_api_v1_ci_hosts__host_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/ci-hosts/{host_id}/test": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["test_ci_host_api_v1_ci_hosts__host_id__test_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/ci-hosts/activity": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["ci_activity_api_v1_ci_hosts_activity_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/oauth/apps": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["oauth_apps_api_v1_oauth_apps_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/oauth/apps/{provider}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put: operations["save_oauth_app_api_v1_oauth_apps__provider__put"];
        post?: never;
        delete: operations["clear_oauth_app_api_v1_oauth_apps__provider__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/oauth/{provider}/start": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["oauth_start_api_v1_oauth__provider__start_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/oauth/{provider}/callback": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["oauth_callback_api_v1_oauth__provider__callback_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/oauth/{provider}/hosts/{login}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["disconnect_oauth_host_api_v1_oauth__provider__hosts__login__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/oauth/github/install": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["github_install_api_v1_oauth_github_install_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/integrations/github/installations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["github_installations_api_v1_integrations_github_installations_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/integrations/github/installations/version": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["github_installations_version_api_v1_integrations_github_installations_version_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/oauth/github/manifest": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["github_manifest_api_v1_oauth_github_manifest_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/oauth/github/manifest/callback": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["github_manifest_callback_api_v1_oauth_github_manifest_callback_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/connections": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["connections_api_v1_connections_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/connections/{kind}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["disconnect_api_v1_connections__kind__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["projects_api_v1_projects_get"];
        put?: never;
        post: operations["create_project_api_v1_projects_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["project_api_v1_projects__project_id__get"];
        put?: never;
        post?: never;
        delete: operations["delete_project_api_v1_projects__project_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/context/prompt": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["project_context_prompt_api_v1_projects__project_id__context_prompt_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/archived": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put: operations["archive_project_api_v1_projects__project_id__archived_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/team": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put: operations["set_project_team_api_v1_projects__project_id__team_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/repositories/known": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["repository_known_api_v1_repositories_known_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_apps_api_apps_get_in_project"];
        put?: never;
        post: operations["add_app_api_v1_projects__project_id__apps_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/init": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["init_app_api_v1_projects__project_id__apps_init_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_detail_api_apps__id__get_in_project"];
        put?: never;
        post?: never;
        delete: operations["delete_app_api_v1_projects__project_id__apps__app_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/archived": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put: operations["archive_app_api_v1_projects__project_id__apps__app_id__archived_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/removal": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_removal_api_v1_projects__project_id__apps__app_id__removal_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/apps/move": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["move_apps_api_v1_apps_move_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/apps/{app_id}/move": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["move_app_api_v1_apps__app_id__move_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/host": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put: operations["set_app_host_api_v1_projects__project_id__apps__app_id__host_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/releases": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["releases_api_v1_projects__project_id__apps__app_id__releases_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/pull-requests": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["pull_requests_api_v1_projects__project_id__apps__app_id__pull_requests_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/imports": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["sync_imports_api_v1_projects__project_id__apps__app_id__imports_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/context-prompt": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_context_prompt_api_v1_projects__project_id__apps__app_id__context_prompt_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/view": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_view_api_v1_projects__project_id__apps__app_id__view_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ci": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["ci_runs_api_v1_projects__project_id__apps__app_id__ci_get"];
        put: operations["link_ci_api_v1_projects__project_id__apps__app_id__ci_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ci/sync": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["sync_ci_api_v1_projects__project_id__apps__app_id__ci_sync_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ci/run": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["start_ci_api_v1_projects__project_id__apps__app_id__ci_run_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ci/runs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["pipeline_runs_api_v1_projects__project_id__apps__app_id__ci_runs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ci/queue": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["pipeline_queue_api_v1_projects__project_id__apps__app_id__ci_queue_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ci/deploy-runs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["deploy_runs_api_v1_projects__project_id__apps__app_id__ci_deploy_runs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ci/checks": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["pipeline_checks_api_v1_projects__project_id__apps__app_id__ci_checks_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ci/runs/{number}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["pipeline_run_api_v1_projects__project_id__apps__app_id__ci_runs__number__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ci/runs/{number}/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["cancel_pipeline_run_api_v1_projects__project_id__apps__app_id__ci_runs__number__cancel_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ci/runs/{number}/retry": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["retry_pipeline_run_api_v1_projects__project_id__apps__app_id__ci_runs__number__retry_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ci/runs/{number}/log": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["pipeline_log_api_v1_projects__project_id__apps__app_id__ci_runs__number__log_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ci/runs/{number}/prompt": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["pipeline_fix_prompt_api_v1_projects__project_id__apps__app_id__ci_runs__number__prompt_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ci/runs/{number}/log/download": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["pipeline_log_download_api_v1_projects__project_id__apps__app_id__ci_runs__number__log_download_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ci/runs/{number}/tests": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["pipeline_tests_api_v1_projects__project_id__apps__app_id__ci_runs__number__tests_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ci/runs/{number}/artifacts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["pipeline_artifacts_api_v1_projects__project_id__apps__app_id__ci_runs__number__artifacts_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ci/runs/{number}/artifacts/download": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["pipeline_artifact_api_v1_projects__project_id__apps__app_id__ci_runs__number__artifacts_download_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/deployments": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["deployments_api_v1_projects__project_id__apps__app_id__deployments_get"];
        put?: never;
        post: operations["record_deployment_api_v1_projects__project_id__apps__app_id__deployments_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/deployments/sync": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["sync_deployments_api_v1_projects__project_id__apps__app_id__deployments_sync_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/deployments/{deployment_id}/prompt": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["deploy_fix_prompt_api_v1_projects__project_id__apps__app_id__deployments__deployment_id__prompt_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/deploy-strategies": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["deploy_strategies_api_v1_deploy_strategies_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/scopes/{scope}/strategies": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["scope_strategies_api_v1_projects__project_id__apps__app_id__scopes__scope__strategies_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/deployments/steps": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["steps_of_deployments_api_v1_projects__project_id__apps__app_id__deployments_steps_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/deployments/{deployment_id}/steps": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["deployment_steps_api_v1_projects__project_id__apps__app_id__deployments__deployment_id__steps_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/deployments/{deployment_id}/events": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["deployment_events_api_v1_projects__project_id__apps__app_id__deployments__deployment_id__events_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/deployments/{deployment_id}/promote": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["promote_deployment_api_v1_projects__project_id__apps__app_id__deployments__deployment_id__promote_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/deployments/{deployment_id}/pause": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["pause_deployment_api_v1_projects__project_id__apps__app_id__deployments__deployment_id__pause_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/deployments/{deployment_id}/resume": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["resume_deployment_api_v1_projects__project_id__apps__app_id__deployments__deployment_id__resume_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/deployments/{deployment_id}/abort": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["abort_deployment_api_v1_projects__project_id__apps__app_id__deployments__deployment_id__abort_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/releases/{tag}/readiness": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["readiness_api_v1_projects__project_id__apps__app_id__releases__tag__readiness_get"];
        put?: never;
        post: operations["check_readiness_api_v1_projects__project_id__apps__app_id__releases__tag__readiness_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/releases/{tag}/readiness/prompt": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["readiness_prompt_api_v1_projects__project_id__apps__app_id__releases__tag__readiness_prompt_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/releases/{tag}/notes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["apply_release_notes_api_v1_projects__project_id__apps__app_id__releases__tag__notes_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/scopes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["scopes_api_v1_projects__project_id__apps__app_id__scopes_get"];
        put?: never;
        post: operations["create_scope_api_v1_projects__project_id__apps__app_id__scopes_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/scopes/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["scopes_health_api_v1_projects__project_id__apps__app_id__scopes_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/scopes/{name}/health-check": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put: operations["set_scope_health_check_api_v1_projects__project_id__apps__app_id__scopes__name__health_check_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/scopes/{name}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put: operations["update_scope_api_v1_projects__project_id__apps__app_id__scopes__name__put"];
        post?: never;
        delete: operations["delete_scope_api_v1_projects__project_id__apps__app_id__scopes__name__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/scopes/{name}/destroy": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["destroy_scope_api_v1_projects__project_id__apps__app_id__scopes__name__destroy_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/deploy-targets": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["deploy_targets_api_v1_projects__project_id__apps__app_id__deploy_targets_get"];
        put?: never;
        post: operations["add_deploy_target_api_v1_projects__project_id__apps__app_id__deploy_targets_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/deploy-targets/{name}/rollback-prompt": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["rollback_prompt_api_v1_projects__project_id__apps__app_id__deploy_targets__name__rollback_prompt_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/deploy-targets/{name}/migrate-name": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["migrate_name_api_v1_projects__project_id__apps__app_id__deploy_targets__name__migrate_name_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/deploy-targets/{name}/overlay": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put: operations["apply_overlay_api_v1_projects__project_id__apps__app_id__deploy_targets__name__overlay_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/deploy-targets/{name}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put: operations["update_deploy_target_api_v1_projects__project_id__apps__app_id__deploy_targets__name__put"];
        post?: never;
        delete: operations["remove_deploy_target_api_v1_projects__project_id__apps__app_id__deploy_targets__name__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/change-runs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["change_runs_api_v1_projects__project_id__apps__app_id__change_runs_get"];
        put?: never;
        post: operations["start_change_run_api_v1_projects__project_id__apps__app_id__change_runs_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/change-runs/{run_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["change_run_api_v1_projects__project_id__apps__app_id__change_runs__run_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/change-runs/{run_id}/merge": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["merge_change_run_api_v1_projects__project_id__apps__app_id__change_runs__run_id__merge_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/settings/change-flow": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["change_flow_api_v1_settings_change_flow_get"];
        put: operations["set_change_flow_api_v1_settings_change_flow_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/runtime": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["runtime_api_v1_projects__project_id__apps__app_id__runtime_get"];
        put?: never;
        post: operations["change_runtime_api_v1_projects__project_id__apps__app_id__runtime_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/observe/{signal}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["observe_api_v1_projects__project_id__apps__app_id__observe__signal__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/adoption": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["adoption_api_v1_projects__project_id__adoption_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/install": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["install_api_v1_projects__project_id__install_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/install/plan": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["install_plan_api_v1_projects__project_id__install_plan_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/adoption/{app_id}/prompt": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["adoption_prompt_api_v1_projects__project_id__adoption__app_id__prompt_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ai-fix": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["start_ai_fix_api_v1_projects__project_id__apps__app_id__ai_fix_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ai-fix/{job_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["ai_fix_run_api_v1_projects__project_id__apps__app_id__ai_fix__job_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ai-fix/{job_id}/transcript": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["ai_fix_transcript_api_v1_projects__project_id__apps__app_id__ai_fix__job_id__transcript_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/ai-fix/{job_id}/cancel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["cancel_ai_fix_api_v1_projects__project_id__apps__app_id__ai_fix__job_id__cancel_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/back-merge": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["back_merge_api_v1_projects__project_id__apps__app_id__back_merge_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/sync-develop": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["sync_develop_api_v1_projects__project_id__apps__app_id__sync_develop_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/branch-status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["branch_status_api_v1_projects__project_id__apps__app_id__branch_status_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/branches/prune": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["prune_app_branches_api_v1_projects__project_id__apps__app_id__branches_prune_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/branches/prune": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["prune_organization_branches_api_v1_branches_prune_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/context": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_project_context_api_v1_projects__project_id__context_get"];
        put?: never;
        post: operations["create_project_context_api_v1_projects__project_id__context_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/context/{entry_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_project_context_api_v1_projects__project_id__context__entry_id__get"];
        put?: never;
        post?: never;
        delete: operations["delete_project_context_api_v1_projects__project_id__context__entry_id__delete"];
        options?: never;
        head?: never;
        patch: operations["change_project_context_api_v1_projects__project_id__context__entry_id__patch"];
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/context": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_app_context_api_v1_projects__project_id__apps__app_id__context_get"];
        put?: never;
        post: operations["create_app_context_api_v1_projects__project_id__apps__app_id__context_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/context/proposals": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_app_context_proposals_api_v1_projects__project_id__apps__app_id__context_proposals_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/context/proposals/{entry_id}/save": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["save_app_context_proposal_api_v1_projects__project_id__apps__app_id__context_proposals__entry_id__save_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/context/proposals/{entry_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["discard_app_context_proposal_api_v1_projects__project_id__apps__app_id__context_proposals__entry_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/context/{entry_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_app_context_api_v1_projects__project_id__apps__app_id__context__entry_id__get"];
        put?: never;
        post?: never;
        delete: operations["delete_app_context_api_v1_projects__project_id__apps__app_id__context__entry_id__delete"];
        options?: never;
        head?: never;
        patch: operations["change_app_context_api_v1_projects__project_id__apps__app_id__context__entry_id__patch"];
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/agent-sessions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_agent_sessions_api_v1_projects__project_id__apps__app_id__agent_sessions_get"];
        put?: never;
        post: operations["create_agent_session_api_v1_projects__project_id__apps__app_id__agent_sessions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/agent-sessions/{session_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_agent_session_api_v1_projects__project_id__apps__app_id__agent_sessions__session_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch: operations["update_agent_session_api_v1_projects__project_id__apps__app_id__agent_sessions__session_id__patch"];
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/agent-sessions/{session_id}/close": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["close_agent_session_api_v1_projects__project_id__apps__app_id__agent_sessions__session_id__close_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/agent-sessions/{session_id}/events": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_agent_session_events_api_v1_projects__project_id__apps__app_id__agent_sessions__session_id__events_get"];
        put?: never;
        post: operations["record_agent_session_event_api_v1_projects__project_id__apps__app_id__agent_sessions__session_id__events_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/agent-sessions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_organization_agent_sessions_api_v1_agent_sessions_get"];
        put?: never;
        post: operations["create_organization_agent_session_api_v1_agent_sessions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/agent-sessions/{session_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_organization_agent_session_api_v1_agent_sessions__session_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/agent-sessions/{session_id}/close": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["close_organization_agent_session_api_v1_agent_sessions__session_id__close_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/agent-sessions/{session_id}/events": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_organization_agent_session_events_api_v1_agent_sessions__session_id__events_get"];
        put?: never;
        post: operations["record_organization_agent_session_event_api_v1_agent_sessions__session_id__events_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/agent-sessions/settings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_agent_settings_api_v1_projects__project_id__agent_sessions_settings_get"];
        put: operations["put_agent_settings_api_v1_projects__project_id__agent_sessions_settings_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/events/stream": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["stream_events_api_v1_events_stream_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/live/events": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["publish_live_events_api_v1_live_events_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/live/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["live_status_api_v1_live_status_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/live/tasks": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_live_tasks_api_v1_live_tasks_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/live/tasks/{key}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_live_task_api_v1_live_tasks__key__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/live/tasks/{key}/logs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_live_task_logs_api_v1_live_tasks__key__logs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/live/routines": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_live_routines_api_v1_live_routines_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/live/routines/{key}/runs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_live_routine_runs_api_v1_live_routines__key__runs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/live/machines": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_live_machines_api_v1_live_machines_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/live/stream": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["stream_live_api_v1_live_stream_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/live/settings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_live_settings_api_v1_projects__project_id__live_settings_get"];
        put: operations["put_live_settings_api_v1_projects__project_id__live_settings_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/import/github/organizations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["github_organizations_api_v1_import_github_organizations_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/import/github/organizations/{login}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["github_organization_api_v1_import_github_organizations__login__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/import/github": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["import_github_api_v1_import_github_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/import/{host_id}/organizations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["organizations_api_v1_import__host_id__organizations_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/import/{host_id}/organizations/{login}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["organization_api_v1_import__host_id__organizations__login__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/import": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["import_organization_api_v1_import_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_apps_api_apps_get"];
        put?: never;
        post: operations["add_app_api_apps_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/init": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["init_app_api_apps_init_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_detail_api_apps__id__get"];
        put?: never;
        post?: never;
        delete: operations["remove_app_api_apps__id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/sync": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["sync_app_api_apps__id__sync_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/gitflow": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_gitflow_api_apps__id__gitflow_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/gitflow/prompt": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_gitflow_prompt_api_apps__id__gitflow_prompt_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/commits": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_commits_api_apps__id__commits_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/tags": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_tags_api_apps__id__tags_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/releases": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_releases_api_apps__id__releases_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/branches": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_branches_api_apps__id__branches_get"];
        put?: never;
        post: operations["start_branch_api_apps__id__branches_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/release": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["app_release_api_apps__id__release_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/next-version": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_next_version_api_apps__id__next_version_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/deploy": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["app_deploy_api_apps__id__deploy_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/diagnose": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_diagnose_api_apps__id__diagnose_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/branches/plan": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["plan_branch_api_apps__id__branches_plan_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/checkout": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["checkout_api_apps__id__checkout_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/pull-request": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["propose_pull_request_api_apps__id__pull_request_get"];
        put?: never;
        post: operations["open_pull_request_api_apps__id__pull_request_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/merge": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["merge_pull_request_api_apps__id__merge_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/issues": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["create_issue_api_apps__id__issues_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/push": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["push_branch_api_apps__id__push_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/manifest": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["read_manifest_api_apps__id__manifest_get"];
        put: operations["write_manifest_api_apps__id__manifest_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/manifest/export": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["export_manifest_api_apps__id__manifest_export_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/cloud": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put: operations["set_cloud_api_apps__id__cloud_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/services": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["add_service_api_apps__id__services_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/changes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["changes_api_apps__id__changes_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/install": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["install_platform_api_apps__id__install_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/discard": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["discard_api_apps__id__discard_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/apps/{id}/commit": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["commit_api_apps__id__commit_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/version": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["version_api_version_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/matrix": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["matrix_api_matrix_get"];
        put?: never;
        post: operations["matrix_with_sources_api_matrix_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/gitflow/rules": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["gitflow_rules_api_gitflow_rules_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/templates/prompt": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["template_prompt_api_templates_prompt_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/jobs/{id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["job_api_v1_jobs__id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/jobs/{id}/logs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["job_logs_api_v1_jobs__id__logs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/jobs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["jobs_api_v1_jobs_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/protection": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["protection_status_api_v1_projects__project_id__apps__app_id__protection_get"];
        put: operations["set_protection_api_v1_projects__project_id__apps__app_id__protection_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/protection/apply": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["apply_protection_api_v1_projects__project_id__apps__app_id__protection_apply_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/settings/protection": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["protection_default_api_v1_settings_protection_get"];
        put: operations["set_protection_default_api_v1_settings_protection_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/freezes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_freezes_api_v1_freezes_get"];
        put?: never;
        post: operations["create_freeze_api_v1_freezes_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/freezes/{freeze_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["delete_freeze_api_v1_freezes__freeze_id__delete"];
        options?: never;
        head?: never;
        patch: operations["change_freeze_api_v1_freezes__freeze_id__patch"];
        trace?: never;
    };
    "/api/v1/calendar": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["calendar_api_v1_calendar_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/approval-policies": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["approval_policies_api_v1_approval_policies_get"];
        put: operations["save_approval_policies_api_v1_approval_policies_put"];
        post?: never;
        delete: operations["drop_approval_policies_api_v1_approval_policies_delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/approval-policies/preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["preview_approval_policies_api_v1_approval_policies_preview_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/approvals": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_approvals_api_v1_approvals_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/approvals/counts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["approval_counts_api_v1_approvals_counts_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/approvals/{request_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_approval_api_v1_approvals__request_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/approvals/{request_id}/approve": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["approve_api_v1_approvals__request_id__approve_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/approvals/{request_id}/reject": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["reject_api_v1_approvals__request_id__reject_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hub/items": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["search_items_api_v1_hub_items_get"];
        put?: never;
        post: operations["create_item_api_v1_hub_items_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hub/items/{item_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_item_api_v1_hub_items__item_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hub/items/{item_id}/versions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["publish_version_api_v1_hub_items__item_id__versions_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hub/items/{item_id}/versions/{version}/download": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["download_version_api_v1_hub_items__item_id__versions__version__download_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hub/items/{item_id}/versions/{version}/yank": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["yank_version_api_v1_hub_items__item_id__versions__version__yank_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hub/items/{item_id}/install:preview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["preview_install_api_v1_hub_items__item_id__install_preview_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/hub/items/{item_id}/install": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["install_item_api_v1_hub_items__item_id__install_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/services": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_services_api_v1_projects__project_id__apps__app_id__services_get"];
        put?: never;
        post: operations["add_service_api_apps__id__services_post_in_project"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/services/{kind}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put: operations["enable_service_api_v1_projects__project_id__apps__app_id__services__kind__put"];
        post?: never;
        delete: operations["disable_service_api_v1_projects__project_id__apps__app_id__services__kind__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/services/secrets/runtime-tokens": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_runtime_tokens_api_v1_projects__project_id__apps__app_id__services_secrets_runtime_tokens_get"];
        put?: never;
        post: operations["issue_runtime_token_api_v1_projects__project_id__apps__app_id__services_secrets_runtime_tokens_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/services/secrets/runtime-tokens/{token_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["revoke_runtime_token_api_v1_projects__project_id__apps__app_id__services_secrets_runtime_tokens__token_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/services/secrets": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_secrets_api_v1_projects__project_id__apps__app_id__services_secrets_get"];
        put?: never;
        post: operations["create_secret_api_v1_projects__project_id__apps__app_id__services_secrets_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/services/secrets/access-log": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["secrets_access_log_api_v1_projects__project_id__apps__app_id__services_secrets_access_log_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/services/secrets/{secret_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["get_secret_api_v1_projects__project_id__apps__app_id__services_secrets__secret_id__get"];
        put: operations["overwrite_secret_api_v1_projects__project_id__apps__app_id__services_secrets__secret_id__put"];
        post?: never;
        delete: operations["delete_secret_api_v1_projects__project_id__apps__app_id__services_secrets__secret_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/services/secrets/{secret_id}/scopes/{scope}/retry": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["retry_secret_scope_api_v1_projects__project_id__apps__app_id__services_secrets__secret_id__scopes__scope__retry_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/runtime/secrets": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["read_runtime_secrets_api_v1_runtime_secrets_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/runtime/secrets/{name}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["read_runtime_secret_api_v1_runtime_secrets__name__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/services/secrets/connections": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["list_connections_api_v1_services_secrets_connections_get"];
        put?: never;
        post: operations["create_connection_api_v1_services_secrets_connections_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/services/secrets/backends/{plugin}/connect.yaml": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["connect_template_api_v1_services_secrets_backends__plugin__connect_yaml_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/services/secrets/connections/{connection_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["delete_connection_api_v1_services_secrets_connections__connection_id__delete"];
        options?: never;
        head?: never;
        patch: operations["update_connection_api_v1_services_secrets_connections__connection_id__patch"];
        trace?: never;
    };
    "/api/v1/services/secrets/connections/{connection_id}/default": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["make_default_connection_api_v1_services_secrets_connections__connection_id__default_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/services/secrets/connections/{connection_id}/test": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["test_connection_api_v1_services_secrets_connections__connection_id__test_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/services/secrets/policy": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["read_secret_policy_api_v1_services_secrets_policy_get"];
        put: operations["set_secret_policy_api_v1_services_secrets_policy_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/security": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["project_security_api_v1_projects__project_id__security_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/security/apps": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["project_security_apps_api_v1_projects__project_id__security_apps_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/security/trend": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["project_security_trend_api_v1_projects__project_id__security_trend_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/security/prompt": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["project_security_prompt_api_v1_projects__project_id__security_prompt_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/security/scan": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["project_security_scan_api_v1_projects__project_id__security_scan_get"];
        put?: never;
        post: operations["scan_project_security_api_v1_projects__project_id__security_scan_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/security/fix-pr": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["open_security_fix_pr_api_v1_projects__project_id__security_fix_pr_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/security/risks": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["accept_risk_api_v1_projects__project_id__security_risks_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/security/risks/{vuln_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["revoke_risk_api_v1_projects__project_id__security_risks__vuln_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/plugins": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["plugins_api_v1_plugins_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/plugins/{slug}/options": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["plugin_options_api_v1_plugins__slug__options_get"];
        put: operations["set_plugin_options_api_v1_plugins__slug__options_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/connections/deploy": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["last_checks_api_v1_connections_deploy_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/connections/deploy/{plugin}/check": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["last_check_api_v1_connections_deploy__plugin__check_get"];
        put?: never;
        post: operations["check_api_v1_connections_deploy__plugin__check_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/connections/deploy/{plugin}/prompt": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["fix_prompt_api_v1_connections_deploy__plugin__prompt_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/.well-known/openid-configuration": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["openid_configuration__well_known_openid_configuration_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/.well-known/jwks.json": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["jwks__well_known_jwks_json_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/identity/token": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["identity_token_api_v1_identity_token_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/dashboard": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["dashboard_api_v1_dashboard_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/dashboard/in-progress": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["dashboard_in_progress_api_v1_dashboard_in_progress_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/insights": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["insights_api_v1_insights_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/activity": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_activity_api_v1_projects__project_id__apps__app_id__activity_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/releases/{tag}/timeline": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["timeline_api_v1_projects__project_id__apps__app_id__releases__tag__timeline_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/access/audit": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["audit_api_v1_access_audit_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/access/grants": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["grants_api_v1_access_grants_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/access/syncs": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["run_sync_api_v1_access_syncs_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/access/people/{person}/grants": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["grant_person_api_v1_access_people__person__grants_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/access/people/{person}/grants/{service}/{resource}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["revoke_person_api_v1_access_people__person__grants__service___resource__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/access/people/{person}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete: operations["offboard_person_api_v1_access_people__person__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/access/branch-protection": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["branch_protection_api_v1_access_branch_protection_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/access/repo-settings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["repo_settings_api_v1_access_repo_settings_get"];
        put: operations["set_repo_settings_api_v1_access_repo_settings_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/access/repo-settings/default": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["repo_settings_default_api_v1_access_repo_settings_default_get"];
        put: operations["set_repo_settings_default_api_v1_access_repo_settings_default_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/access/github/branch-protection": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["github_branch_protection_api_v1_access_github_branch_protection_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/access/github/repo-settings": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["github_repo_settings_api_v1_access_github_repo_settings_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["health_api_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/instance/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["instance_health_api_v1_instance_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/instance/test-email": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["send_test_email_api_v1_instance_test_email_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/feedback": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["send_feedback_api_v1_feedback_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/sync": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["sync_app_api_apps__id__sync_post_in_project"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/gitflow": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_gitflow_api_apps__id__gitflow_get_in_project"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/gitflow/prompt": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_gitflow_prompt_api_apps__id__gitflow_prompt_get_in_project"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/commits": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_commits_api_apps__id__commits_get_in_project"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/tags": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_tags_api_apps__id__tags_get_in_project"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/versions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_releases_api_apps__id__releases_get_in_project"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/branches": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_branches_api_apps__id__branches_get_in_project"];
        put?: never;
        post: operations["start_branch_api_apps__id__branches_post_in_project"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/release": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["app_release_api_apps__id__release_post_in_project"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/next-version": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_next_version_api_apps__id__next_version_get_in_project"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/deploy": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["app_deploy_api_apps__id__deploy_post_in_project"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/diagnose": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["app_diagnose_api_apps__id__diagnose_get_in_project"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/branches/plan": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["plan_branch_api_apps__id__branches_plan_get_in_project"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/checkout": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["checkout_api_apps__id__checkout_post_in_project"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/pull-request": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["propose_pull_request_api_apps__id__pull_request_get_in_project"];
        put?: never;
        post: operations["open_pull_request_api_apps__id__pull_request_post_in_project"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/merge": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["merge_pull_request_api_apps__id__merge_post_in_project"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/issues": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["create_issue_api_apps__id__issues_post_in_project"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/push": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["push_branch_api_apps__id__push_post_in_project"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/manifest": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["read_manifest_api_apps__id__manifest_get_in_project"];
        put: operations["write_manifest_api_apps__id__manifest_put_in_project"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/manifest/export": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["export_manifest_api_apps__id__manifest_export_post_in_project"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/cloud": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put: operations["set_cloud_api_apps__id__cloud_put_in_project"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/changes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["changes_api_apps__id__changes_get_in_project"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/install": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["install_platform_api_apps__id__install_post_in_project"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/discard": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["discard_api_apps__id__discard_post_in_project"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/projects/{project_id}/apps/{app_id}/commit": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["commit_api_apps__id__commit_post_in_project"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        AcceptRiskRequest: {
            vuln_id: string;
            app_id?: string | null;
            reason: string;
            until?: string | null;
        };
        AcceptedRisk: {
            vuln_id: string;
            app_id?: string | null;
            reason: string;
            until?: string | null;
            by?: string | null;
        };
        AcceptedRiskView: {
            reason: string;
            until?: string | null;
            by?: string | null;
        };
        AccessCatalog: {
            roles: components["schemas"]["RoleInfo"][];
            team_roles: components["schemas"]["RoleInfo"][];
            permissions: components["schemas"]["PermissionInfo"][];
            scopes: components["schemas"]["ScopeInfo"][];
            default_scopes: string[];
        };
        AccessLog: {
            items: components["schemas"]["AccessLogView"][];
        };
        AccessLogView: {
            id: string;
            secret_id: string | null;
            name: string;
            scope: string;
            action: string;
            outcome: string;
            version: number | null;
            actor_id: string | null;
            detail: string;
            created_at: string;
        };
        ActionPreview: {
            action: "deploy_critical" | "deploy_high_medium" | "deploy_test_low" | "rollback" | "release" | "merge" | "team_membership" | "app_settings" | "repo_settings";
            enabled: boolean;
            required: number;
            approvers: components["schemas"]["ResolvedApprover"][];
            count: number;
            escalated: boolean;
            sole_approver: boolean;
            text: string;
            warnings: components["schemas"]["PreviewWarning"][];
        };
        ActiveDeployment: {
            app_id: string;
            app: string;
            project_id: string;
            project: string;
            id: string;
            target: string;
            kind: string;
            stage?: string | null;
            version: string;
            status: string;
            started_at?: string | null;
            url?: string | null;
        };
        ActiveOrganizationRequest: {
            organization_id: string;
        };
        AddAppRequest: {
            url: string;
            name?: string | null;
            install?: components["schemas"]["InstallSpec"] | null;
            credentials?: components["schemas"]["SourceCredentials"] | null;
        };
        AddAppToProject: {
            url: string;
            install?: components["schemas"]["InstallSpec"] | null;
        };
        AddCiHostRequest: {
            kind: string;
            name: string | null;
            base_url: string;
            token: string;
            username: string | null;
        };
        AddHostRequest: {
            kind: string;
            name: string | null;
            token: string;
            base_url: string | null;
            username: string | null;
            default_owner: string | null;
        };
        AddMemberRequest: {
            organization_id: string;
            name: string;
            email: string;
            password: string;
            role: string;
        };
        AddTemplateSource: {
            name: string;
            url: string;
            ref: string | null;
        };
        AdoptionPullRequest: {
            number: number;
            url: string;
        };
        AdoptionRow: {
            app_id: string;
            name: string;
            registry_id: string;
            state: string;
            reason?: string | null;
            type?: string | null;
            language?: string | null;
            ci?: string | null;
            change?: string | null;
            version?: string | null;
            branch?: string | null;
            pull_request?: components["schemas"]["AdoptionPullRequest"] | null;
            checked_at?: string | null;
        };
        AgentSettings: {
            visibility: "project" | "maintainers" | "owner";
        };
        AiDropped: {
            field: string;
            reason: string;
        };
        AiFixEvent: {
            at: string;
            step: string;
            detail: string;
        };
        AiFixIssue: {
            number: number;
            url: string;
        };
        AiFixPullRequest: {
            number: number;
            url: string;
        };
        AiFixQueued: {
            job_id: string;
            mode: "ci" | "sandbox";
            status: "queued" | "running" | "waiting_ci" | "pr_opened" | "ready" | "unverified" | "no_pr" | "failed" | "cancelled";
        };
        AiFixRequest: {
            kind: "security_fix_ai" | "ci_fix_ai";
            run?: number | null;
            job: string;
            pull_request?: number | null;
        };
        AiFixRunView: {
            job_id: string;
            app_id: string;
            kind: "security_fix_ai" | "ci_fix_ai";
            mode: "ci" | "sandbox";
            status: "queued" | "running" | "waiting_ci" | "pr_opened" | "ready" | "unverified" | "no_pr" | "failed" | "cancelled";
            attempt: number;
            max_attempts: number;
            cancel_requested: boolean;
            base?: string | null;
            branch?: string | null;
            isolation?: string | null;
            summary?: string | null;
            reason?: string | null;
            tests?: string | null;
            provider?: string | null;
            model?: string | null;
            steps: number;
            usage: components["schemas"]["AiFixUsage"];
            pull_request?: components["schemas"]["AiFixPullRequest"] | null;
            issue?: components["schemas"]["AiFixIssue"] | null;
            head_sha?: string | null;
            events: components["schemas"]["AiFixEvent"][];
            created_at: string;
            finished_at?: string | null;
        };
        AiFixTranscript: {
            job_id: string;
            entries: {
                [key: string]: unknown;
            }[];
        };
        AiFixUsage: {
            input_tokens: number;
            output_tokens: number;
        };
        AiProviderInfo: {
            name: string;
            models: string[];
            default_model: string;
        };
        AiSandbox: {
            status: "ready" | "unavailable";
            reason: string;
            isolation: string;
            network: string;
        };
        AiSettingsUpdate: {
            enabled: boolean;
            provider: string;
            model: string;
            mode?: ("ci" | "sandbox") | null;
            monthly_token_limit: number;
            api_key?: string | null;
        };
        AiSettingsView: {
            enabled: boolean;
            available: boolean;
            provider: string;
            model: string;
            mode: "ci" | "sandbox";
            effective_model: string;
            has_key: boolean;
            key_hint?: string | null;
            monthly_token_limit: number;
            usage: components["schemas"]["AiUsageInfo"];
            providers: components["schemas"]["AiProviderInfo"][];
            updated_by?: string | null;
            updated_at?: string | null;
            sandbox?: components["schemas"]["AiSandbox"] | null;
        };
        AiTaskJob: {
            job_id: string;
            task: string;
            status: string;
            error?: string | null;
            result?: components["schemas"]["AiTaskOutcome"] | null;
        };
        AiTaskOutcome: {
            task: string;
            value: {
                [key: string]: unknown;
            };
            dropped: components["schemas"]["AiDropped"][];
            evidence: string[];
            usage: components["schemas"]["AiTaskUsage"];
            provider: string;
            model: string;
            prompt_version: string;
            digest: string;
            attempts: number;
            skipped: string[];
            notices: string[];
            reused: boolean;
            result_id?: string | null;
        };
        AiTaskRequest: {
            params: {
                [key: string]: unknown;
            };
        };
        AiTaskStarted: {
            job_id: string;
            task: string;
        };
        AiTaskUsage: {
            input_tokens: number;
            output_tokens: number;
        };
        AiUsageInfo: {
            month: string;
            input_tokens: number;
            output_tokens: number;
            calls: number;
            total: number;
        };
        AppActivity: {
            events: components["schemas"]["Event"][];
        };
        AppAdded: {
            id: string;
            registry_id: string;
            name: string;
            installed?: string[] | null;
            report?: components["schemas"]["InstallReport"] | null;
        };
        AppComponent: {
            name: string;
            path: string;
            last_version?: string | null;
        };
        AppConfigBody: {
            content: string;
            mirrored?: boolean | null;
        };
        AppDetail: {
            id: string;
            url: string;
            default_branch: string;
            project: components["schemas"]["AppMeta"];
            source_host: {
                [key: string]: string;
            };
            deploy: {
                [key: string]: unknown;
            };
            release: {
                [key: string]: string;
            };
            services: {
                [key: string]: unknown;
            };
            links: components["schemas"]["OperationalLink"][];
            last_version?: string | null;
            components: components["schemas"]["AppComponent"][];
            branch: string;
            latest_tag?: string | null;
            clean: boolean;
            snapshot_at?: string | null;
        };
        AppEntry: {
            id: string;
            name: string;
            url: string;
            default_branch: string;
            installed?: string[] | null;
            report?: components["schemas"]["InstallReport"] | null;
        };
        AppHostRequest: {
            source_host_id?: string | null;
        };
        AppIn: {
            name: string;
            remote: string;
        };
        AppInProject: {
            id: string;
            name: string;
            registry_id: string;
            source_host_id?: string | null;
            last_synced_at?: string | null;
            tearing_down: boolean;
            ci?: string | null;
            archived_at?: string | null;
            url?: string | null;
            default_branch?: string | null;
        };
        AppInitialized: {
            id: string;
            registry_id: string;
            name: string;
            pushed: boolean;
        };
        AppInstall: {
            app_id: string;
            type?: string | null;
            language?: string | null;
            ci?: string | null;
        };
        AppMeta: {
            name: string;
            type?: string | null;
            stack?: string | null;
            template?: string | null;
            language?: string | null;
            ci?: string | null;
        };
        AppMove: {
            id: string;
            registry_id: string;
            name: string;
            from_project: components["schemas"]["ProjectRef"];
            to_project: components["schemas"]["ProjectRef"];
            moved: boolean;
        };
        AppProduction: {
            scope: string;
            version?: string | null;
        };
        AppPrune: {
            app_id: string;
            app: string;
            branches: components["schemas"]["PruneItem"][];
            deleted: string[];
            failed: {
                [key: string]: string;
            };
            error?: string | null;
        };
        AppRemoval: {
            id: string;
            registry_id: string;
            name: string;
            scopes: number;
            deployments: number;
            readiness: number;
            vulnerabilities: number;
            scanned: boolean;
            jobs: number;
            ci_link: boolean;
            code_host: boolean;
            protection: boolean;
            adoption: boolean;
            open_sessions?: number;
            drafts: boolean;
            manifest: boolean | null;
            lost: string[];
            warnings: string[];
        };
        AppRow: {
            id: string;
            name: string;
            url: string;
            exists: boolean;
            language?: string | null;
            type?: string | null;
            deploy_target?: string | null;
            last_version?: string | null;
            branch?: string | null;
        };
        AppScreen: {
            detail: components["schemas"]["AppDetail"];
            gitflow: components["schemas"]["GitflowReport"];
            commits: components["schemas"]["Commit"][];
            branches: components["schemas"]["Branch"][];
            tags: string[];
            releases: components["schemas"]["Release"][];
            manifest: components["schemas"]["AppConfigBody"];
            changes: components["schemas"]["Changes"];
            hosts: components["schemas"]["HostRow"][];
            rules: components["schemas"]["GitflowRules"];
        };
        AppSecurity: {
            app_id: string;
            name: string;
            critical: number;
            high: number;
            medium: number;
            low: number;
            production?: components["schemas"]["AppProduction"] | null;
            sources: string[];
            scanned_at?: string | null;
            error?: string | null;
        };
        AppSecurityList: {
            items: components["schemas"]["AppSecurity"][];
        };
        AppServiceView: {
            kind: string;
            name: string;
            provider: string;
            enabled_by: string | null;
            created_at: string;
            summary?: {
                [key: string]: number;
            };
        };
        AppServices: {
            items: components["schemas"]["AppServiceView"][];
            available: components["schemas"]["ServiceKindView"][];
        };
        ApprovalCounts: {
            pending: number;
            history: number;
            to_decide: number;
        };
        ApprovalDecisionRequest: {
            note?: string | null;
        };
        ApprovalHeld: {
            approval: string;
            message: string;
        };
        ApprovalList: {
            items: components["schemas"]["ApprovalRequestView"][];
            counts: components["schemas"]["ApprovalCounts"];
        };
        ApprovalPolicies: {
            project_id: string | null;
            source: "project" | "organization" | "default";
            overridden: boolean;
            rules: components["schemas"]["ApprovalRules"];
            actions: components["schemas"]["PolicyAction"][];
            updated_at: string | null;
            updated_by: string | null;
            can_edit: boolean;
            organization?: components["schemas"]["PolicyFloor"] | null;
            ineffective: string[];
        };
        ApprovalPoliciesChange: {
            rules?: components["schemas"]["ApprovalRules"] | null;
            actions: components["schemas"]["PolicyActionChange"][];
        };
        ApprovalPreview: {
            items: components["schemas"]["ProjectPreview"][];
        };
        ApprovalRequestView: {
            id: string;
            kind: "deploy" | "rollback" | "release" | "merge" | "team_membership" | "app_settings" | "repo_settings";
            action: "deploy_critical" | "deploy_high_medium" | "deploy_test_low" | "rollback" | "release" | "merge" | "team_membership" | "app_settings" | "repo_settings";
            title: string;
            status: "pending" | "approved" | "rejected" | "expired" | "cancelled";
            project: components["schemas"]["Named"] | null;
            team: components["schemas"]["Named"] | null;
            app: components["schemas"]["Named"] | null;
            scope: string | null;
            criticality: string | null;
            version: string | null;
            job_id?: string | null;
            requested_by: components["schemas"]["RequestPerson"] | null;
            requested_via: string | null;
            agent: boolean;
            created_at: string;
            opened_at: string | null;
            expires_at: string;
            decided_at: string | null;
            emailed_at: string | null;
            reason: string | null;
            required: number;
            approvals: number;
            escalated: boolean;
            approvers: components["schemas"]["RequestApprover"][];
            decisions: components["schemas"]["RequestDecision"][];
            policy: {
                [key: string]: unknown;
            };
            snapshot: {
                [key: string]: unknown;
            };
            can_decide: boolean;
            why_not: string | null;
            events?: components["schemas"]["RequestEvent"][] | null;
        };
        ApprovalRules: {
            email_approvers: boolean;
            no_self_approval: boolean;
        };
        AppsMoved: {
            dry_run: boolean;
            project: components["schemas"]["ProjectRef"];
            apps: components["schemas"]["AppMove"][];
        };
        Archived: {
            archived: boolean;
        };
        Audit: {
            organization_members: number;
            imported?: string[];
            services: components["schemas"]["ServiceAudit"][];
        };
        AuditEventRow: {
            id: string;
            kind: string;
            actor_id?: string | null;
            actor?: string | null;
            subject: string;
            payload: {
                [key: string]: unknown;
            };
            at: string;
        };
        AuditPage: {
            organization_members: number;
            imported?: string[];
            services: components["schemas"]["ServiceAudit"][];
            total: number;
            page: number;
            per: number;
        };
        AuthStatus: {
            configured: boolean;
            users: number;
            organizations: number;
            password_recovery: boolean;
            google: boolean;
            setup: "open" | "closed";
        };
        BackMergeSetting: {
            mode: "auto" | "manual";
        };
        BackMergeState: {
            back_merge?: components["schemas"]["BackMergeView"] | null;
        };
        BackMergeView: {
            id: string;
            status: "waiting" | "pending" | "merged" | "closed" | "failed";
            mode: "auto" | "manual";
            trigger: string;
            stable: string;
            ref: string;
            branch: string;
            reason?: string | null;
            missing: components["schemas"]["MissingCommit"][];
            pr_number?: number | null;
            pr_url?: string | null;
            merge_sha?: string | null;
            created_at: string;
            updated_at: string;
        };
        BackendView: {
            slug: string;
            name: string;
            package: string;
            options: components["schemas"]["PluginOption"][];
        };
        Batch: {
            machine: components["schemas"]["MachineIn"];
            events: components["schemas"]["EventIn"][];
        };
        BatchResult: {
            accepted: number;
            duplicates: number;
            rejected: components["schemas"]["Rejection"][];
            last_seq: number;
        };
        Branch: {
            name: string;
            date: string;
            sha?: string | null;
            kind?: string | null;
            protected: boolean;
            stable: boolean;
            problem?: string | null;
        };
        BranchProtection: {
            org: string;
            repos: components["schemas"]["RepoProtection"][];
        };
        BranchPushed: {
            branch: string;
            created: boolean;
            commits: string[];
            pull_request?: components["schemas"]["PushedPullRequest"] | null;
        };
        BranchResult: {
            branch: string;
            base: string;
            pushed: boolean;
            warning?: string | null;
        };
        BranchStatus: {
            name: string;
            sha: string;
            date?: string | null;
            ahead: number;
            pr_state: "open" | "merged" | "closed" | "none";
            pr_number?: number | null;
            tip_is_pr_head?: boolean | null;
            protected: boolean;
            default: boolean;
            bump_only: boolean;
            kind?: string | null;
            problem?: string | null;
            stable: boolean;
        };
        BriefView: {
            markdown: string;
        };
        BrowserSessionOut: {
            id: string;
            created_at: string;
            updated_at: string;
            expires_at: string;
            ip_address?: string | null;
            user_agent?: string | null;
            current: boolean;
        };
        Calendar: {
            month: string;
            timezone: string;
            today: string;
            apps: components["schemas"]["CalendarApp"][];
            days: components["schemas"]["CalendarDay"][];
            freezes: components["schemas"]["FreezeView"][];
        };
        CalendarApp: {
            id: string;
            name: string;
            project_id: string;
        };
        CalendarBand: {
            freeze_id: string;
            name: string;
            starts: string | null;
            ends: string | null;
        };
        CalendarDay: {
            date: string;
            in_month: boolean;
            deploys: components["schemas"]["CalendarDeploys"][];
            freezes: components["schemas"]["CalendarBand"][];
            held: number;
        };
        CalendarDeploys: {
            app_id: string;
            app: string;
            project_id: string;
            count: number;
            last_version: string;
            last_at: string;
        };
        Change: {
            action: "add" | "change" | "remove";
            service: string;
            account: string;
            resource: string;
            level: string;
            previous?: string | null;
            status: "planned" | "applied" | "refused" | "failed";
            detail?: string | null;
        };
        ChangeEvent: {
            at: string;
            step: string;
            detail: string;
        };
        ChangeFlowSetting: {
            mode: "automatic" | "manual";
        };
        ChangeMerge: {
            plan: components["schemas"]["MergeResult"];
            run: components["schemas"]["ChangeRunView"];
        };
        ChangeMergeRequest: {
            dry_run: boolean;
        };
        ChangePasswordRequest: {
            current_password: string;
            new_password: string;
        };
        ChangeRef: {
            number: number;
            url: string;
        };
        ChangeRunList: {
            default_mode: "automatic" | "manual";
            items: components["schemas"]["ChangeRunView"][];
        };
        ChangeRunRequest: {
            mode?: ("automatic" | "manual") | null;
            overlay?: string | null;
            release: boolean;
            scope?: string | null;
        };
        ChangeRunView: {
            id: string;
            mode: "automatic" | "manual";
            status: "queued" | "running" | "waiting_ci" | "releasing" | "deploying" | "open" | "blocked" | "failed" | "done";
            reason?: string | null;
            title: string;
            overlay?: string | null;
            files: string[];
            base: string;
            branch: string;
            head_sha: string;
            merge_sha: string;
            issue?: components["schemas"]["ChangeRef"] | null;
            pull_request?: components["schemas"]["ChangeRef"] | null;
            release: boolean;
            scope?: string | null;
            release_tag?: string | null;
            release_job?: string | null;
            deploy_job?: string | null;
            mergeable: boolean;
            events: components["schemas"]["ChangeEvent"][];
            created_at: string;
            finished_at?: string | null;
        };
        Changes: {
            files: string[];
            clean: boolean;
        };
        CheckStep: {
            step: string;
            ok: boolean;
        };
        CheckedOut: {
            branch: string;
        };
        CheckoutRequest: {
            branch: string;
        };
        CiActivity: {
            hosts: components["schemas"]["CiHostActivity"][];
        };
        CiActivityPage: {
            hosts: components["schemas"]["CiHostActivity"][];
            total: number;
            page: number;
            per: number;
        };
        CiAppRef: {
            project_id: string;
            app_id: string;
            name: string;
            job: string;
        };
        CiArtifact: {
            path: string;
            size?: number | null;
        };
        CiArtifacts: {
            artifacts: components["schemas"]["CiArtifact"][];
        };
        CiChange: {
            sha: string;
            author?: string | null;
            message: string;
        };
        CiCheck: {
            name: string;
            status: string;
            url?: string | null;
            run?: number | null;
            job?: string | null;
            started_at?: string | null;
            duration_ms?: number | null;
            elapsed_ms?: number | null;
        };
        CiChecks: {
            kind: string;
            ref: string;
            checks: components["schemas"]["CiCheck"][];
            problems: string[];
        };
        CiDeployRun: {
            target: string;
            run: components["schemas"]["CiPipelineRun"];
        };
        CiDeployRuns: {
            runs: components["schemas"]["CiDeployRun"][];
        };
        CiExecutorRow: {
            node: string;
            busy: boolean;
            number?: number | null;
            app?: components["schemas"]["CiAppRef"] | null;
        };
        CiFixPromptView: {
            markdown: string;
        };
        CiHostActivity: {
            id: string;
            name: string;
            kind: string;
            queue?: components["schemas"]["CiQueueRow"][] | null;
            executors?: components["schemas"]["CiExecutorRow"][] | null;
            error?: string | null;
        };
        CiHostRow: {
            id: string;
            kind: string;
            name: string;
            base_url: string;
            username?: string | null;
            created_at: string;
            problem?: string | null;
        };
        CiJob: {
            name: string;
            kind: string;
            label: string;
        };
        CiJobError: {
            job: string;
            error: string;
        };
        CiLink: {
            kind: string;
            ci_host_id?: string | null;
            job: string;
            deploys: boolean;
        };
        CiLinkRequest: {
            ci_host_id?: string | null;
            job: string;
        };
        CiLogChunk: {
            text: string;
            next_start: number;
            more: boolean;
            truncated: boolean;
            start: number;
            size?: number | null;
        };
        CiPendingInput: {
            id: string;
            message: string;
        };
        CiPipelineRun: {
            job: string;
            number: number;
            status: string;
            name?: string | null;
            url?: string | null;
            branch?: string | null;
            sha?: string | null;
            trigger?: string | null;
            started_at?: string | null;
            duration_ms?: number | null;
        };
        CiPipelines: {
            kind: string;
            jobs: components["schemas"]["CiJob"][];
            runs: components["schemas"]["CiPipelineRun"][];
            errors: components["schemas"]["CiJobError"][];
            total: number;
            page: number;
            per: number;
        };
        CiQueueRow: {
            since?: string | null;
            why?: string | null;
            app?: components["schemas"]["CiAppRef"] | null;
        };
        CiRunAction: {
            number: number;
            job: string;
            action: string;
            url?: string | null;
        };
        CiRunDetail: {
            run: components["schemas"]["CiPipelineRun"];
            job: components["schemas"]["CiJob"];
            parameters: {
                [key: string]: string;
            };
            causes: string[];
            changes: components["schemas"]["CiChange"][];
            stages?: components["schemas"]["CiStage"][] | null;
            pending_inputs?: components["schemas"]["CiPendingInput"][] | null;
            waiting?: string | null;
            supports: components["schemas"]["CiSupports"];
        };
        CiRunRow: {
            id: string;
            source: string;
            job: string;
            number: number;
            status: string;
            name?: string | null;
            url?: string | null;
            branch?: string | null;
            sha?: string | null;
            trigger?: string | null;
            started_at?: string | null;
            duration_ms?: number | null;
            synced_at: string;
        };
        CiRuns: {
            link: components["schemas"]["CiLink"];
            runs: components["schemas"]["CiRunRow"][];
            error?: string | null;
            total: number;
            page: number;
            per: number;
        };
        CiStage: {
            id: string;
            name: string;
            status: string;
            started_at?: string | null;
            duration_ms?: number | null;
            parent_id?: string | null;
        };
        CiStartRequest: {
            ref: string;
        };
        CiStarted: {
            id: string;
            url?: string | null;
            ref: string;
        };
        CiSupports: {
            log: boolean;
            tests: boolean;
            artifacts: boolean;
        };
        CiTestFailure: {
            name: string;
            class_name: string;
            message: string;
            stack: string;
        };
        CiTestReport: {
            total: number;
            passed: number;
            failed: number;
            skipped: number;
            failures: components["schemas"]["CiTestFailure"][];
        };
        CiTests: {
            report?: components["schemas"]["CiTestReport"] | null;
        };
        CloudRequest: {
            target: string;
            source?: components["schemas"]["SourceSpec"] | string | null;
        };
        Commit: {
            sha: string;
            subject: string;
            author: string;
            date: string;
        };
        CommitBranch: {
            kind: string;
            code: string;
            slug?: string | null;
        };
        CommitPullRequest: {
            number: number;
            url: string;
        };
        CommitRequest: {
            message: string;
            push: boolean;
            branch?: components["schemas"]["CommitBranch"] | null;
            pull_request: boolean;
            direct: boolean;
            credentials?: components["schemas"]["SourceCredentials"] | null;
        };
        CommitResult: {
            sha: string;
            branch: string;
            pushed: boolean;
            pull_request?: components["schemas"]["CommitPullRequest"] | null;
        };
        ConnectionChange: {
            name?: string | null;
            account?: string | null;
            region?: string | null;
            role?: string | null;
            options?: {
                [key: string]: string;
            } | null;
        };
        ConnectionFixPromptView: {
            markdown: string;
        };
        ConnectionRequest: {
            plugin: string;
            name: string;
            account: string;
            region: string;
            role: string;
            options: {
                [key: string]: string;
            };
            default: boolean;
        };
        ConnectionResult: {
            plugin: string;
            status?: string | null;
            detail: string;
            facts: {
                [key: string]: string;
            };
            checked_at?: string | null;
        };
        ConnectionRow: {
            kind: string;
            label: string;
            configured: boolean;
            connected: boolean;
            login?: string | null;
            base_url?: string | null;
            scopes?: string[] | null;
            asked: string[];
            missing: string[];
            expires_at?: string | null;
            connected_at?: string | null;
        };
        ConnectionTest: {
            status: string;
            detail: string;
            steps: components["schemas"]["CheckStep"][];
            connection: components["schemas"]["ConnectionView"];
        };
        ConnectionView: {
            id: string;
            plugin: string;
            name: string;
            account: string;
            region: string;
            role: string;
            options: {
                [key: string]: string;
            };
            is_default: boolean;
            state: string;
            detail: string;
            checked_at: string | null;
            created_at: string;
            updated_at: string;
        };
        Connections: {
            items: components["schemas"]["ConnectionView"][];
            backends: components["schemas"]["BackendView"][];
        };
        CreateOrganizationRequest: {
            name: string;
            slug: string;
            git_author_name?: string | null;
            git_author_email?: string | null;
        };
        CreateProjectRequest: {
            name: string;
            description: string | null;
            team_id?: string | null;
        };
        CreateTeamRequest: {
            name: string;
            description: string | null;
        };
        Created: {
            id: string;
            name: string;
            slug: string;
        };
        Dashboard: {
            apps: number;
            deployments_today: {
                [key: string]: number;
            };
            ci_today: {
                [key: string]: number;
            };
            releases_week: number;
            without_ci: components["schemas"]["app__schemas__insights__AppRef"][];
            events: components["schemas"]["Event"][];
            in_progress: components["schemas"]["ActiveDeployment"][];
        };
        DeployFixPromptView: {
            markdown: string;
        };
        DeployKindRow: {
            kind: string;
            label: string;
            source: "builtin" | "plugin" | "overlay";
            plugin?: string | null;
            connected: boolean;
            reason?: string | null;
            overlay?: string | null;
            icon?: string | null;
            description: string;
        };
        DeployRequest: {
            stage?: string | null;
            scope?: string | null;
            dry_run: boolean;
            version?: string | null;
            target?: string | null;
            force: boolean;
            skip_gates?: string[] | null;
            reason?: string | null;
            strategy?: string | null;
            strategy_config?: {
                [key: string]: unknown;
            } | null;
            safety?: {
                [key: string]: unknown;
            } | null;
        };
        DeployResult: {
            target: string;
            ok: boolean;
            version: string;
            url?: string | null;
            error?: string | null;
            failure?: string | null;
        };
        DeployStrategies: {
            strategies: components["schemas"]["StrategyRow"][];
            safety_schema: {
                [key: string]: unknown;
            };
        };
        DeployTargetList: {
            targets: components["schemas"]["DeployTargetRow"][];
            kinds: components["schemas"]["DeployKindRow"][];
            scopes: string[];
            guarded_scopes: string[];
            runners: string[];
            overlaps: {
                [key: string]: string[];
            };
            pending: boolean;
            held?: {
                [key: string]: unknown;
            } | null;
        };
        DeployTargetRequest: {
            name?: string | null;
            kind: string;
            run_by: string;
            stages?: string[];
            workflow?: string | null;
            job?: string | null;
            version_parameter?: string | null;
            stage_parameter?: string | null;
            observe?: boolean | null;
            options?: {
                [key: string]: unknown;
            };
            overlay: boolean;
        };
        DeployTargetRow: {
            name: string;
            kind: string;
            run_by: string;
            stages: string[];
            workflow: string;
            job: string;
            version_parameter: string;
            stage_parameter: string;
            observe: boolean | null;
            options: {
                [key: string]: unknown;
            };
            legacy: boolean;
            legacy_names?: string[];
            overlay: "not_needed" | "missing" | "pending" | "applied";
            overlay_name?: string | null;
            guarded: boolean;
        };
        DeploymentControl: {
            deployment: components["schemas"]["DeploymentRow"];
            steps: components["schemas"]["StepRow"][];
            queued: boolean;
            live?: string | null;
        };
        DeploymentEventRow: {
            id: string;
            kind: string;
            title: string;
            detail?: string | null;
            actor?: string | null;
            at: string;
        };
        DeploymentRow: {
            id: string;
            target: string;
            kind: string;
            stage?: string | null;
            version: string;
            release_id?: string | null;
            sha?: string | null;
            status: string;
            executor: string;
            job_id?: string | null;
            ci_run_id?: string | null;
            url?: string | null;
            actor?: string | null;
            error?: string | null;
            started_at?: string | null;
            finished_at?: string | null;
            verified_at?: string | null;
            synced_at: string;
            strategy: string;
            strategy_config?: {
                [key: string]: unknown;
            } | null;
            safety?: {
                [key: string]: unknown;
            } | null;
            operations?: string[] | null;
            force_reason?: string | null;
            skipped_gates?: string[] | null;
            traffic?: components["schemas"]["Traffic"] | null;
            stale: boolean;
        };
        Deployments: {
            targets: components["schemas"]["TargetRow"][];
            summary: components["schemas"]["ScopeSummary"][];
            deployments: components["schemas"]["DeploymentRow"][];
            error?: string | null;
        };
        DeploymentsPage: {
            targets: components["schemas"]["TargetRow"][];
            summary: components["schemas"]["ScopeSummary"][];
            deployments: components["schemas"]["DeploymentRow"][];
            error?: string | null;
            total: number;
            page: number;
            per: number;
        };
        DeviceCodeOut: {
            device_code: string;
            user_code: string;
            verification_uri: string;
            verification_uri_complete: string;
            expires_in: number;
            interval: number;
        };
        DeviceCodeRequest: {
            client_id?: string | null;
            scope?: string | null;
        };
        DeviceDecision: {
            user_code: string;
            grant?: components["schemas"]["GrantIn"] | null;
        };
        DeviceDecisionOut: {
            status: string;
        };
        DeviceRequestOut: {
            status: string;
            requested: string[];
            grant: components["schemas"]["GrantOut"];
            client_id?: string | null;
            expires_at: string;
        };
        DeviceTokenOut: {
            access_token: string;
            token_type: string;
            scope: string;
            expires_in: number;
        };
        DeviceTokenRequest: {
            grant_type: string;
            device_code: string;
            client_id?: string | null;
        };
        Diagnosis: {
            ok: boolean;
            target: string;
            status: string;
            version?: string | null;
            url?: string | null;
            details: {
                [key: string]: string;
            };
        };
        Entries: {
            items: components["schemas"]["EntryView"][];
            can_write: boolean;
            can_delete: boolean;
        };
        EntryChange: {
            title?: string | null;
            body?: string | null;
            tags?: string[] | null;
        };
        EntryRequest: {
            title: string;
            body: string;
            tags?: string[];
        };
        EntryView: {
            id: string;
            project_id: string | null;
            app_id: string | null;
            title: string;
            body: string;
            tags: string[];
            state: string;
            session_id?: string | null;
            created_by: string | null;
            updated_by: string | null;
            created_at: string;
            updated_at: string;
        };
        Event: {
            app_id: string;
            app: string;
            project_id: string;
            project: string;
            kind: string;
            at?: string | null;
            title: string;
            status?: string | null;
            detail?: string | null;
            url?: string | null;
        };
        EventIn: {
            seq: number;
            type: string;
            at: string;
            app?: components["schemas"]["AppIn"] | null;
            data?: {
                [key: string]: unknown;
            };
        };
        EventRequest: {
            kind: "ci_run" | "test_result" | "note" | "milestone" | "review" | "decision" | "blocker";
            title: string;
            status?: string | null;
            detail?: string | null;
            url?: string | null;
        };
        EventView: {
            id: string;
            session_id: string;
            actor_id: string | null;
            kind: string;
            title: string;
            status: string | null;
            detail: string | null;
            url: string | null;
            created_at: string;
        };
        Events: {
            items: components["schemas"]["EventView"][];
        };
        FeedbackRequest: {
            kind: "bug" | "friction" | "idea";
            title: string;
            what_happened: string;
            expected: string;
            tool: string;
            steps: string;
        };
        FeedbackResult: {
            number: number;
            url: string;
            duplicate: boolean;
        };
        FixPromptView: {
            markdown: string;
        };
        FixPullRequest: {
            number: number;
            url: string;
        };
        FloorAction: {
            action: "deploy_critical" | "deploy_high_medium" | "deploy_test_low" | "rollback" | "release" | "merge" | "team_membership" | "app_settings" | "repo_settings";
            enabled: boolean;
            required: number;
            roles: ("maintainer" | "deployer" | "developer")[];
            member_ids: string[];
            expires_hours: number | null;
        };
        ForgotPasswordRequest: {
            email: string;
        };
        FreezeChange: {
            name?: string | null;
            starts_at?: string | null;
            ends_at?: string | null;
            repeat?: ("none" | "weekly") | null;
            criticalities?: ("test" | "low" | "medium" | "high" | "critical")[] | null;
            app_ids?: string[] | null;
            enabled?: boolean | null;
        };
        FreezeRequest: {
            name: string;
            starts_at: string;
            ends_at: string;
            repeat: "none" | "weekly";
            criticalities?: ("test" | "low" | "medium" | "high" | "critical")[];
            app_ids: string[];
            project_id?: string | null;
            enabled: boolean;
        };
        FreezeView: {
            id: string;
            name: string;
            starts_at: string;
            ends_at: string;
            repeat: "none" | "weekly";
            criticalities: string[];
            app_ids: string[];
            project_id: string | null;
            enabled: boolean;
            can_edit: boolean;
            created_at: string;
            updated_at: string;
        };
        Freezes: {
            timezone: string;
            items: components["schemas"]["FreezeView"][];
            can_create_organization: boolean;
            manageable_projects: string[];
        };
        GitAuthor: {
            name: string;
            email: string;
        };
        GitHubAppManifestRequest: {
            origin?: string | null;
            host: string;
            return_to: string | null;
            github_org: string | null;
        };
        GitflowReport: {
            branch: string;
            problems: string[];
            checked_commits: number;
            ok: boolean;
            stable?: string | null;
            behind: components["schemas"]["MissingCommit"][];
            hooks: string[];
        };
        GitflowRules: {
            kinds: string[];
            protected: string[];
            types: string[];
        };
        GoogleCallbackRequest: {
            origin?: string | null;
            code: string;
            state: string;
            verifier: string;
            ip_address?: string | null;
            user_agent?: string | null;
        };
        GoogleSigned: {
            user: components["schemas"]["UserOut"];
            session: components["schemas"]["SessionOut"];
            next: string;
        };
        GoogleStartOut: {
            url: string;
            verifier: string;
        };
        GoogleStartRequest: {
            origin?: string | null;
            next: string;
        };
        GrantIn: {
            scope?: string[];
            organization_id?: string | null;
            project_id?: string | null;
            app_id?: string | null;
        };
        GrantOut: {
            scope?: string[];
            organization_id?: string | null;
            project_id?: string | null;
            app_id?: string | null;
        };
        GrantRow: {
            service: string;
            account: string;
            resource: string;
            level: string;
            person?: string | null;
            source?: string | null;
        };
        HTTPValidationError: {
            detail?: components["schemas"]["ValidationError"][];
        };
        Health: {
            status: string;
            database: boolean;
            migrations: boolean;
            workers: {
                [key: string]: boolean;
            };
        };
        HostOwnerRequest: {
            owner: string;
        };
        HostRow: {
            id: string;
            kind: string;
            name: string;
            base_url?: string | null;
            username?: string | null;
            default_owner?: string | null;
            auth_kind: string;
            login?: string | null;
            created_at: string;
        };
        HostTokenRequest: {
            token: string;
        };
        IdentityOut: {
            user: components["schemas"]["UserOut"];
            session: components["schemas"]["SessionOut"];
            organization?: components["schemas"]["OrganizationOut"] | null;
            organizations: components["schemas"]["OrganizationOut"][];
            role?: string | null;
            grants: {
                [key: string]: boolean;
            };
        };
        IdentityToken: {
            token: string;
            subject: string;
            audience: string;
            expires_in: number;
            issuer: string;
        };
        IdentityTokenRequest: {
            audience: string;
            project_id?: string | null;
            app_id?: string | null;
        };
        ImportOrganization: {
            login: string;
            name: string;
            kind: string;
            avatar?: string | null;
        };
        ImportOrganizations: {
            organizations: components["schemas"]["ImportOrganization"][];
            install_url?: string | null;
        };
        ImportPerson: {
            login: string;
            name: string;
            email?: string | null;
            avatar?: string | null;
            role: string;
            status: string;
        };
        ImportPreview: {
            organization: string;
            host_kind: string;
            repositories: components["schemas"]["ImportRepository"][];
            projects: components["schemas"]["ImportProject"][];
            teams: components["schemas"]["ImportTeam"][];
            people: components["schemas"]["ImportPerson"][];
            problems: string[];
            limits: string[];
        };
        ImportProject: {
            number: number | string;
            title: string;
            description?: string | null;
            closed: boolean;
            url?: string | null;
            repositories: string[];
            exists: boolean;
        };
        ImportQueued: {
            job: string;
            poll: string;
        };
        ImportRepository: {
            full_name: string;
            name: string;
            description?: string | null;
            private: boolean;
            archived: boolean;
            fork: boolean;
            language?: string | null;
            default_branch: string;
            url: string;
            pushed_at?: string | null;
            imported_as?: string | null;
        };
        ImportRequest: {
            host_id: string;
            organization: string;
            repositories: string[];
            projects: components["schemas"]["ProjectPick"][];
            teams: string[];
            people: string[];
            role: string;
            roles: {
                [key: string]: string;
            };
            people_roles: {
                [key: string]: string;
            };
            project_id?: string | null;
        };
        ImportTeam: {
            slug: string;
            name: string;
            description?: string | null;
            members: string[];
            repositories: string[];
            exists: boolean;
        };
        Imports: {
            releases: components["schemas"]["ReleaseRow"][];
            pull_requests: components["schemas"]["PullRequestRow"][];
            errors: {
                [key: string]: string | null;
            };
        };
        InitAppInProject: {
            type: string;
            stack?: string | null;
            template?: string | null;
            name: string;
            description: string;
            package_name?: string | null;
            github_owner?: string | null;
            author?: string | null;
            license: string;
            ci?: string | null;
            cloud?: string | null;
            git_init: boolean;
            push: boolean;
            private: boolean;
            source?: components["schemas"]["SourceSpec"] | null;
            credentials?: components["schemas"]["SourceCredentials"] | null;
            source_host_id?: string | null;
            template_source?: string | null;
        };
        InitRequest: {
            type: string;
            stack?: string | null;
            template?: string | null;
            name: string;
            description: string;
            package_name?: string | null;
            github_owner?: string | null;
            author?: string | null;
            license: string;
            ci?: string | null;
            cloud?: string | null;
            git_init: boolean;
            push: boolean;
            private: boolean;
            source?: components["schemas"]["SourceSpec"] | null;
            credentials?: components["schemas"]["SourceCredentials"] | null;
        };
        InitResult: {
            id: string;
            name: string;
            url: string;
            template: string;
            cloud?: string | null;
            pushed: boolean;
        };
        Insights: {
            scope: string;
            project_id?: string | null;
            section: string;
            period: number;
            start: string;
            end: string;
            previous_start: string;
            collecting_since?: string | null;
            collecting: string[];
            overview?: components["schemas"]["InsightsOverview"] | null;
            delivery?: components["schemas"]["InsightsDelivery"] | null;
            risk?: components["schemas"]["InsightsRisk"] | null;
        };
        InsightsAppList: {
            items: components["schemas"]["InsightsAppRef"][];
            total: number;
        };
        InsightsAppRef: {
            app_id: string;
            app: string;
            project_id: string;
            project: string;
        };
        InsightsAttention: {
            overdue_critical: components["schemas"]["InsightsVulnerabilityList"];
            stalled_releases: components["schemas"]["InsightsStalledList"];
            without_ci: components["schemas"]["InsightsAppList"];
            off_platform: components["schemas"]["InsightsAppList"];
        };
        InsightsBucket: {
            bucket: string;
            count: number;
        };
        InsightsCadence: {
            project_id: string;
            project: string;
            count: number;
            releases: components["schemas"]["InsightsRelease"][];
        };
        InsightsCi: {
            app_id: string;
            app: string;
            project_id: string;
            project: string;
            ci?: string | null;
            runs: number;
            success_rate?: number | null;
            median_duration_ms?: number | null;
            default_branch_red: number;
            open_pull_requests: number;
        };
        InsightsCiPage: {
            items: components["schemas"]["InsightsCi"][];
            total: number;
            page: number;
            per_page: number;
        };
        InsightsDelivery: {
            dora: components["schemas"]["InsightsDoraSet"];
            stages: components["schemas"]["InsightsStages"];
            cadence: components["schemas"]["InsightsCadence"][];
            ci: components["schemas"]["InsightsCiPage"];
        };
        InsightsDora: {
            value?: number | null;
            tier?: string | null;
            weeks: components["schemas"]["InsightsPoint"][];
        };
        InsightsDoraSet: {
            deploy_frequency: components["schemas"]["InsightsDora"];
            lead_time: components["schemas"]["InsightsDora"];
            change_failure_rate: components["schemas"]["InsightsDora"];
            time_to_restore: components["schemas"]["InsightsDora"];
        };
        InsightsGovernance: {
            on_platform: components["schemas"]["InsightsShare"];
            protected_branch: components["schemas"]["InsightsShare"];
            conventional_commits: components["schemas"]["InsightsShare"];
            with_ci: components["schemas"]["InsightsShare"];
            deploy_by_tag: components["schemas"]["InsightsShare"];
            reviewed: components["schemas"]["InsightsShare"];
        };
        InsightsKpis: {
            deploys: components["schemas"]["InsightsStat"];
            change_failure_rate: components["schemas"]["InsightsStat"];
            lead_time: components["schemas"]["InsightsStat"];
            time_to_restore: components["schemas"]["InsightsStat"];
            open_vulnerabilities: components["schemas"]["InsightsStat"];
            apps_on_platform: components["schemas"]["InsightsStat"];
        };
        InsightsOverview: {
            kpis: components["schemas"]["InsightsKpis"];
            weekly: components["schemas"]["InsightsWeek"][];
            attention: components["schemas"]["InsightsAttention"];
            projects: components["schemas"]["InsightsProjectPage"];
        };
        InsightsPoint: {
            start: string;
            value?: number | null;
        };
        InsightsProject: {
            project_id: string;
            project: string;
            health: string;
            apps: number;
            deploys: number;
            change_failure_rate?: number | null;
            lead_time?: number | null;
            critical: number;
            high: number;
            gitflow?: number | null;
        };
        InsightsProjectPage: {
            items: components["schemas"]["InsightsProject"][];
            total: number;
            page: number;
            per_page: number;
        };
        InsightsRelease: {
            tag: string;
            app: string;
            at: string;
        };
        InsightsRisk: {
            severity: {
                [key: string]: number;
            };
            sla: components["schemas"]["InsightsSla"][];
            aging: components["schemas"]["InsightsBucket"][];
            vulnerabilities: components["schemas"]["InsightsVulnerabilityPage"];
            governance: components["schemas"]["InsightsGovernance"];
            by_team?: components["schemas"]["InsightsTeamGovernance"][] | null;
        };
        InsightsShare: {
            count: number;
            total: number;
            share?: number | null;
        };
        InsightsSla: {
            severity: string;
            days: number;
            fixed: number;
            within: number;
            open: number;
            overdue: number;
        };
        InsightsStages: {
            code_to_pr?: number | null;
            review_wait?: number | null;
            ci_and_merge?: number | null;
            merge_to_prod?: number | null;
        };
        InsightsStalled: {
            app_id: string;
            app: string;
            project_id: string;
            project: string;
            tag?: string | null;
            days_since_tag: number;
            commits: number;
            more: boolean;
        };
        InsightsStalledList: {
            items: components["schemas"]["InsightsStalled"][];
            total: number;
            days: number;
        };
        InsightsStat: {
            value?: number | null;
            previous?: number | null;
            delta?: number | null;
            total?: number | null;
        };
        InsightsTeamGovernance: {
            on_platform: components["schemas"]["InsightsShare"];
            protected_branch: components["schemas"]["InsightsShare"];
            conventional_commits: components["schemas"]["InsightsShare"];
            with_ci: components["schemas"]["InsightsShare"];
            deploy_by_tag: components["schemas"]["InsightsShare"];
            reviewed: components["schemas"]["InsightsShare"];
            team_id?: string | null;
            team?: string | null;
            projects: number;
        };
        InsightsVulnerability: {
            app_id: string;
            app: string;
            project_id: string;
            project: string;
            vuln_id?: string | null;
            package?: string | null;
            versions?: string[] | null;
            severity: string;
            open_days: number;
            sla_days?: number | null;
            overdue: boolean;
            state?: string | null;
        };
        InsightsVulnerabilityList: {
            items: components["schemas"]["InsightsVulnerability"][];
            total: number;
        };
        InsightsVulnerabilityPage: {
            items: components["schemas"]["InsightsVulnerability"][];
            total: number;
            page: number;
            per_page: number;
            redacted: boolean;
        };
        InsightsWeek: {
            start: string;
            success: number;
            failed: number;
        };
        InstallPlan: {
            item_id: string;
            slug: string;
            kind: string;
            version: string;
            sha256: string;
            size: number;
            target: string;
            files: string[];
            dry_run: boolean;
            install_id?: string | null;
        };
        InstallQueued: {
            job: string;
            poll: string;
        };
        InstallReport: {
            ci: string;
            detected_ci: string[];
            warnings: string[];
            ci_snippet: string;
        };
        InstallRequest: {
            target: string;
            version?: string | null;
        };
        InstallSpec: {
            type: string;
            language?: string | null;
            ci?: string | null;
        };
        InstallationRow: {
            account: string;
            kind: string;
            repositories: string;
            administration: string;
            contents: string;
            actions: string;
            canCreateRepos: boolean;
            selected?: string[] | null;
            configureUrl?: string | null;
            installationId?: string | null;
            avatar?: string | null;
            htmlUrl?: string | null;
            targetType?: string | null;
            suspendedAt?: string | null;
            selectedTotal?: number | null;
            status: string;
        };
        InstallationsVersion: {
            version: number;
        };
        Installed: {
            installed: string[];
            report?: components["schemas"]["InstallReport"] | null;
        };
        InstanceHealthOut: {
            status: string;
            database: boolean;
            migrations: boolean;
            workers: {
                [key: string]: boolean;
            };
            version: string;
            api: string;
            queue: components["schemas"]["QueueRow"][];
            integrations: components["schemas"]["Integrations"];
        };
        Integrations: {
            smtp: components["schemas"]["SmtpOut"];
            oauth_apps: components["schemas"]["OAuthAppState"][];
        };
        InvitationRow: {
            id: string;
            email?: string | null;
            login?: string | null;
            host_kind?: string | null;
            teams: string[];
            team_roles: components["schemas"]["TeamRole"][];
            role?: string | null;
            status: string;
            expires_at: string;
            created_at: string;
            inviter: string;
            emailed_at?: string | null;
            email_error?: string | null;
            email_state: string;
        };
        InviteRequest: {
            email: string;
            role: string;
            teams: components["schemas"]["TeamSeat"][];
            team_ids: string[];
        };
        IssueTokenRequest: {
            name: string;
            scope: string;
            organization_id?: string | null;
            project_id?: string | null;
            app_id?: string | null;
        };
        ItemDetail: {
            id: string;
            kind: components["schemas"]["Kind"];
            scope: components["schemas"]["Visibility"];
            slug: string;
            name: string;
            description: string;
            tags: string[];
            project_id: string | null;
            app_id: string | null;
            created_by: string | null;
            created_at: string;
            latest?: string | null;
            quality_score?: number | null;
            targets: string[];
            versions: components["schemas"]["VersionView"][];
            can_yank: boolean;
        };
        ItemRequest: {
            kind: components["schemas"]["Kind"];
            slug: string;
            name: string;
            description: string;
            tags?: string[];
            project_id?: string | null;
            app_id?: string | null;
        };
        ItemView: {
            id: string;
            kind: components["schemas"]["Kind"];
            scope: components["schemas"]["Visibility"];
            slug: string;
            name: string;
            description: string;
            tags: string[];
            project_id: string | null;
            app_id: string | null;
            created_by: string | null;
            created_at: string;
            latest?: string | null;
            quality_score?: number | null;
            targets: string[];
        };
        Items: {
            items: components["schemas"]["ItemView"][];
        };
        JobLogsOut: {
            lines: components["schemas"]["LogLine"][];
            next: number;
            status: string;
            kind: string;
            no_worker: boolean;
            waiting?: string | null;
            finished: boolean;
        };
        JobOut: {
            id: string;
            kind: string;
            status: string;
            app_id?: string | null;
            attempts: number;
            no_worker: boolean;
            waiting?: string | null;
            stage?: string | null;
            dry_run?: boolean | null;
            version?: string | null;
            force_reason?: string | null;
            skipped_gates?: string[] | null;
            by?: string | null;
            started_at?: string | null;
            result?: unknown | null;
            error?: string | null;
            created_at: string;
            updated_at: string;
            finished_at?: string | null;
        };
        JobPage: {
            items: components["schemas"]["JobOut"][];
            total: number;
            page: number;
            per: number;
        };
        Kind: "skill" | "plugin" | "asset";
        LiveSettings: {
            enabled: boolean;
            audience: "me" | "team" | "project" | "org";
            detail: "status" | "logs";
        };
        LiveStatus: {
            can_publish: boolean;
            projects: components["schemas"]["PublishProject"][];
        };
        LogLine: {
            seq: number;
            at: string;
            line: string;
        };
        LogLineView: {
            line_no: number;
            at: string;
            text: string;
            step_id?: string | null;
        };
        LogPage: {
            lines: components["schemas"]["LogLineView"][];
            detail: "logs" | "status_only";
            next_after?: number | null;
        };
        MachineIn: {
            id: string;
            name: string;
            os: string;
            studio_version: string;
        };
        MachineView: {
            id: string;
            name: string;
            os: string;
            studio_version: string;
            online: boolean;
            last_seen_at: string;
            running_tasks: number;
            active_routines: number;
        };
        Machines: {
            items: components["schemas"]["MachineView"][];
        };
        Manifest: {
            target: string;
            state: string;
            manifest: {
                [key: string]: unknown;
            };
        };
        ManifestCallbackRequest: {
            code?: string | null;
            state?: string | null;
        };
        Matrix: {
            projects: components["schemas"]["MatrixProject"][];
            clouds: components["schemas"]["MatrixCloud"][];
            services: components["schemas"]["MatrixService"][];
            sources: components["schemas"]["SourceStatus"][];
            types: components["schemas"]["MatrixType"][];
            stacks: components["schemas"]["MatrixStack"][];
        };
        MatrixCloud: {
            name: string;
            types: string[];
            languages: string[];
            description: string;
            source: string;
            icon?: string | null;
            url?: string | null;
        };
        MatrixProject: {
            type: string;
            stack: string;
            template: string;
            default: boolean;
            description: string;
            source: string;
            plain: boolean;
            framework?: string | null;
            language?: string | null;
            icon?: string | null;
            stack_icon?: string | null;
            path?: string | null;
            url?: string | null;
        };
        MatrixService: {
            name: string;
            providers: string[];
            description: string;
            source: string;
            icon?: string | null;
            url?: string | null;
        };
        MatrixStack: {
            id: string;
            label: string;
            icon?: string | null;
        };
        MatrixType: {
            id: string;
            label: string;
            description: string;
            scope_kind: string;
        };
        Me: {
            user: {
                [key: string]: unknown;
            };
            organization?: {
                [key: string]: unknown;
            } | null;
            organizations?: {
                [key: string]: unknown;
            }[] | null;
            role?: string | null;
            role_label?: string | null;
            scope?: string[] | null;
            permissions: {
                [key: string]: boolean;
            };
            token?: string | null;
            project?: components["schemas"]["Named"] | null;
            app?: components["schemas"]["app__schemas__common__AppRef"] | null;
            min_client_version?: string | null;
            teams: components["schemas"]["TeamRole"][];
        };
        MemberAdded: {
            user_id: string;
            existed: boolean;
            invitation?: components["schemas"]["InvitationRow"] | null;
        };
        MemberRow: {
            user_id: string;
            name: string;
            email?: string | null;
            role: string;
            role_label: string;
            teams: components["schemas"]["TeamRole"][];
        };
        MemberUpdate: {
            role: string;
        };
        MergeRequest: {
            number: number;
            dry_run: boolean;
            credentials?: components["schemas"]["SourceCredentials"] | null;
        };
        MergeResult: {
            number: number;
            url: string;
            head: string;
            base: string;
            sha: string;
            method: string;
            checked_commits: number;
            problems: string[];
            notes?: string[];
            ok: boolean;
            dry_run: boolean;
            merged: boolean;
            merge_sha?: string | null;
        };
        MigrateNameRequest: {
            scope: string;
            dry_run: boolean;
        };
        MissingCommit: {
            sha: string;
            subject: string;
        };
        MoveAppRequest: {
            project: string;
            dry_run: boolean;
        };
        MoveAppsRequest: {
            apps: string[];
            project: string;
            dry_run: boolean;
        };
        NameMoveTarget: {
            target: string;
            kind: string;
            version: string;
            old?: {
                [key: string]: string;
            };
            url?: string | null;
        };
        NameMoveView: {
            scope: string;
            old_prefix: string;
            new_prefix: string;
            targets: components["schemas"]["NameMoveTarget"][];
            dry_run: boolean;
            job?: string | null;
            status?: string | null;
            poll?: string | null;
        };
        Named: {
            id: string;
            name: string;
        };
        NewIssueRequest: {
            title: string;
            body: string;
            labels?: string[];
            credentials?: components["schemas"]["SourceCredentials"] | null;
        };
        NewIssueResult: {
            number: number;
            url: string;
        };
        NextVersion: {
            current: string;
            next: string;
            branch: string;
            prerelease: boolean;
        };
        OAuthAppRequest: {
            client_id: string;
            client_secret: string;
            base_url: string | null;
        };
        OAuthAppRow: {
            provider: string;
            label: string;
            configured: boolean;
            client_id?: string | null;
            base_url?: string | null;
            slug?: string | null;
            has_app_key: boolean;
            scopes: string;
            callback_hint: string;
            owner_avatar?: string | null;
            html_url?: string | null;
            install_new_url?: string | null;
        };
        OAuthAppState: {
            provider: string;
            configured: boolean;
        };
        OAuthCallbackRequest: {
            origin?: string | null;
            code?: string | null;
            state?: string | null;
            installation_id?: string | null;
            error?: string | null;
            error_description?: string | null;
        };
        OAuthFinished: {
            return_to: string;
            query: {
                [key: string]: string;
            };
        };
        OAuthStartRequest: {
            origin?: string | null;
            return_to: string | null;
        };
        OAuthStarted: {
            url: string;
        };
        ObservationView: {
            target: string;
            scope: string;
            items: {
                [key: string]: unknown;
            }[];
        };
        ObserveLimits: {
            since_minutes: number;
            limit: number;
        };
        ObserveView: {
            signal: "logs" | "traces" | "alerts" | "metrics";
            scope: string;
            available: boolean;
            detail?: string | null;
            observations: components["schemas"]["ObservationView"][];
            limits: components["schemas"]["ObserveLimits"];
        };
        Ok: {
            ok: boolean;
        };
        OperationalLink: {
            kind: string;
            url: string;
            scope?: string | null;
        };
        OpenInvitation: {
            id: string;
            email?: string | null;
            login?: string | null;
            host_kind?: string | null;
            role: string;
            status: string;
            expired: boolean;
            inviter: string;
            organization: components["schemas"]["OrganizationOut"];
        };
        OrgSettings: {
            org: string;
            repos: components["schemas"]["RepoSettings"][];
        };
        OrganizationInfo: {
            id: string;
            name: string;
            slug: string;
        };
        OrganizationOut: {
            id: string;
            name: string;
            slug: string;
        };
        OrganizationRow: {
            id: string;
            name: string;
            slug: string;
            role?: string | null;
            role_label?: string | null;
            permissions: {
                [key: string]: boolean;
            };
            grantable_scopes: string[];
            teams: components["schemas"]["TeamRole"][];
        };
        OrganizationUpdate: {
            name?: string | null;
            slug?: string | null;
        };
        Page_AuditEventRow_: {
            items: components["schemas"]["AuditEventRow"][];
            total: number;
            page: number;
            per: number;
        };
        Page_BrowserSessionOut_: {
            items: components["schemas"]["BrowserSessionOut"][];
            total: number;
            page: number;
            per: number;
        };
        Page_CiHostRow_: {
            items: components["schemas"]["CiHostRow"][];
            total: number;
            page: number;
            per: number;
        };
        Page_HostRow_: {
            items: components["schemas"]["HostRow"][];
            total: number;
            page: number;
            per: number;
        };
        Page_InvitationRow_: {
            items: components["schemas"]["InvitationRow"][];
            total: number;
            page: number;
            per: number;
        };
        Page_MemberRow_: {
            items: components["schemas"]["MemberRow"][];
            total: number;
            page: number;
            per: number;
        };
        Page_ProjectRow_: {
            items: components["schemas"]["ProjectRow"][];
            total: number;
            page: number;
            per: number;
        };
        Page_TeamRow_: {
            items: components["schemas"]["TeamRow"][];
            total: number;
            page: number;
            per: number;
        };
        Page_TokenOut_: {
            items: components["schemas"]["TokenOut"][];
            total: number;
            page: number;
            per: number;
        };
        PermissionInfo: {
            id: string;
            description: string;
        };
        PersonGrant: {
            service: string;
            resource: string;
            level: string;
            account?: string | null;
            apply: boolean;
        };
        PersonOut: {
            email: string;
            name: string;
            role?: string | null;
            teams?: string[];
            accounts?: {
                [key: string]: string;
            };
            member: boolean;
        };
        Plan: {
            dry_run: boolean;
            bootstrap: boolean;
            imported?: string[];
            changes?: components["schemas"]["Change"][];
            errors?: string[];
            mapping?: {
                [key: string]: unknown;
            } | null;
            note?: string | null;
        };
        PluginOption: {
            key: string;
            label: string;
            kind: string;
            help: string;
            required: boolean;
            action_label: string;
            action_url: string;
            action_copy: string;
            default: string;
        };
        PluginOptions: {
            options: {
                [key: string]: unknown;
            };
            secrets: string[];
        };
        PluginRow: {
            slug: string;
            name: string;
            package: string;
            version: string;
            description: string;
            min_core: string;
            needs: string[];
            options: components["schemas"]["PluginOption"][];
            error?: string | null;
            checks: boolean;
            kinds: string[];
            latest: string;
            update_available: boolean;
        };
        Plugins: {
            plugins: components["schemas"]["PluginRow"][];
        };
        PolicyAction: {
            action: "deploy_critical" | "deploy_high_medium" | "deploy_test_low" | "rollback" | "release" | "merge" | "team_membership" | "app_settings" | "repo_settings";
            kind: "deploy" | "rollback" | "release" | "merge" | "team_membership" | "app_settings" | "repo_settings";
            label: string;
            hint: string;
            enforced: boolean;
            enabled: boolean;
            required: number;
            roles: ("maintainer" | "deployer" | "developer")[];
            member_ids: string[];
            expires_hours: number | null;
            default_expires_hours: number;
        };
        PolicyActionChange: {
            action: "deploy_critical" | "deploy_high_medium" | "deploy_test_low" | "rollback" | "release" | "merge" | "team_membership" | "app_settings" | "repo_settings";
            enabled: boolean;
            required: number;
            roles: ("maintainer" | "deployer" | "developer")[];
            member_ids: string[];
            expires_hours?: number | null;
        };
        PolicyFloor: {
            rules: components["schemas"]["ApprovalRules"];
            actions: components["schemas"]["FloorAction"][];
        };
        PreviewPerson: {
            user_id: string;
            name: string;
            role: string;
        };
        PreviewTeam: {
            id: string;
            name: string;
            members: components["schemas"]["PreviewPerson"][];
        };
        PreviewWarning: {
            code: "no_approver" | "empty_role" | "not_in_team" | "required_exceeds" | "escalated" | "no_people" | "outside_organization";
            message: string;
            role?: string | null;
        };
        ProjectInstallPlan: {
            job: string;
            finished_at?: string | null;
            branch?: string | null;
            apps: components["schemas"]["ProjectInstallPlanApp"][];
        };
        ProjectInstallPlanApp: {
            app_id: string;
            name: string;
            state: string;
            reason?: string | null;
            skipped: boolean;
            settings?: {
                [key: string]: string;
            } | null;
            plan?: {
                [key: string]: unknown;
            } | null;
        };
        ProjectInstallRequest: {
            apps: (string | components["schemas"]["AppInstall"])[];
            type: string;
            ci?: string | null;
            language?: string | null;
            code: string;
            dry_run: boolean;
        };
        ProjectPick: {
            number: number | string;
            project_id?: string | null;
        };
        ProjectPreview: {
            project_id: string;
            project_name: string;
            source: "project" | "organization" | "default";
            team: components["schemas"]["PreviewTeam"] | null;
            escalation: components["schemas"]["PreviewPerson"][];
            actions: components["schemas"]["ActionPreview"][];
        };
        ProjectRef: {
            id: string;
            name: string;
            slug: string;
        };
        ProjectRow: {
            id: string;
            name: string;
            slug: string;
            description?: string | null;
            archived_at?: string | null;
            team?: components["schemas"]["Named"] | null;
            apps: components["schemas"]["AppInProject"][];
            organization?: components["schemas"]["Named"] | null;
            created_at?: string | null;
            updated_at?: string | null;
            tearing_down: boolean;
            role?: string | null;
            permissions: {
                [key: string]: boolean;
            };
        };
        ProjectSecurity: {
            scanned_at?: string | null;
            scanning: boolean;
            summary: components["schemas"]["SecuritySummary"];
            filters: components["schemas"]["SecurityFilters"];
            items: components["schemas"]["Vulnerability"][];
            total: number;
            page: number;
            per_page: number;
        };
        ProjectTeam: {
            team_id?: string | null;
        };
        Proposals: {
            items: components["schemas"]["EntryView"][];
            can_write: boolean;
        };
        Protection: {
            enforce: boolean;
            source: string;
            organization_default: boolean;
            branches: string[];
            state?: components["schemas"]["ProtectionState"] | null;
            checked_at?: string | null;
            applied_at?: string | null;
            job_id?: string | null;
        };
        ProtectionDefault: {
            enforce: boolean;
        };
        ProtectionFix: {
            label: string;
            url: string;
        };
        ProtectionRequest: {
            enforce?: boolean | null;
        };
        ProtectionRule: {
            rule: string;
            label: string;
            mode: string;
            detail: string;
        };
        ProtectionState: {
            host: string;
            active: boolean;
            branches: string[];
            checks: string[];
            rules: components["schemas"]["ProtectionRule"][];
            drift: string[];
            error?: string | null;
            changed_by?: string | null;
            bypass?: string | null;
            fix?: components["schemas"]["ProtectionFix"] | null;
            unavailable?: string | null;
        };
        Prune: {
            dry_run: boolean;
            total: number;
            apps: components["schemas"]["AppPrune"][];
        };
        PruneItem: {
            branch: string;
            sha: string;
            pr_number?: number | null;
            kind: "closed" | "merged";
            reason: string;
        };
        PruneRequest: {
            dry_run: boolean;
            include_closed: boolean;
            older_than_days?: number | null;
        };
        PublishProject: {
            id: string;
            name: string;
            enabled: boolean;
        };
        Published: {
            version: components["schemas"]["VersionView"];
            report: {
                [key: string]: unknown;
            };
        };
        PullRequestPage: {
            items: components["schemas"]["PullRequestRow"][];
            total: number;
            page: number;
            per: number;
        };
        PullRequestProposal: {
            head: string;
            base: string;
            title: string;
            body: string;
            commits: string[];
        };
        PullRequestRequest: {
            base?: string | null;
            title?: string | null;
            body?: string | null;
            draft: boolean;
            credentials?: components["schemas"]["SourceCredentials"] | null;
        };
        PullRequestResult: {
            number: number;
            url: string;
        };
        PullRequestRow: {
            id: string;
            number: number;
            title: string;
            url: string;
            author?: string | null;
            head: string;
            base: string;
            state: string;
            draft: boolean;
            created_at: string;
            updated_at: string;
            merged_at?: string | null;
            source: string;
        };
        PushBranchRequest: {
            branch: string;
            bundle: string;
            pull_request: boolean;
            title?: string | null;
            body?: string | null;
            draft: boolean;
            credentials?: components["schemas"]["SourceCredentials"] | null;
        };
        PushedPullRequest: {
            number: number;
            url: string;
            existing: boolean;
            updated: boolean;
        };
        QueueRow: {
            kind: string;
            group: string;
            queued: number;
            running: number;
            oldest_queued_seconds?: number | null;
            worker_running: boolean;
        };
        ReadinessCheck: {
            id: string;
            ok: boolean;
            detail: string;
            level: string;
            severity: string;
            fix?: string | null;
            target?: string | null;
        };
        ReadinessPromptView: {
            markdown: string;
        };
        ReadinessQueued: {
            jobs: string[];
            readiness: components["schemas"]["ReadinessRow"][];
        };
        ReadinessRequest: {
            stage?: string | null;
            strategy?: string | null;
        };
        ReadinessRow: {
            stage: string;
            status: string;
            verdict: string;
            ok?: boolean | null;
            checks: components["schemas"]["ReadinessCheck"][];
            job_id?: string | null;
            checked_at?: string | null;
            updated_at?: string | null;
        };
        RecordDeploymentRequest: {
            target: string;
            version: string;
            stage?: string | null;
            url?: string | null;
            sha?: string | null;
            ok: boolean;
        };
        Rejection: {
            seq: number;
            reason: "project_not_found" | "sharing_off" | "no_permission" | "invalid";
        };
        Release: {
            tag: string;
            component: string;
            version: string;
            date: string;
            sha: string;
            subject: string;
            prerelease: boolean;
            latest: boolean;
        };
        ReleaseNotesApplied: {
            tag: string;
            url?: string | null;
            body: string;
            dry_run: boolean;
        };
        ReleaseNotesApply: {
            result_id: string;
            dry_run: boolean;
        };
        ReleasePage: {
            items: components["schemas"]["ReleaseRow"][];
            total: number;
            page: number;
            per: number;
        };
        ReleasePreview: {
            current: string;
            next: string;
            changelog: string;
            branch: string;
            prerelease: boolean;
            dry_run: boolean;
            steps: string[];
            pull_request?: string | null;
            warnings: string[];
            next_step?: string | null;
        };
        ReleaseRequest: {
            level: string;
            dry_run: boolean;
            branch?: string | null;
            component?: string | null;
            name?: string | null;
            notes?: string | null;
            latest: boolean;
            credentials?: components["schemas"]["SourceCredentials"] | null;
        };
        ReleaseRow: {
            id: string;
            tag: string;
            component: string;
            version: string;
            name?: string | null;
            body?: string | null;
            url?: string | null;
            author?: string | null;
            sha?: string | null;
            prerelease: boolean;
            draft: boolean;
            published_at?: string | null;
            source: string;
            synced_at: string;
            readiness: {
                [key: string]: string;
            };
        };
        Removed: {
            removed: string[];
            repositories: string[];
            job?: string | null;
        };
        RepoProtection: {
            repo: string;
            default_branch: string;
            archived: boolean;
            protected?: boolean | null;
            rule_types?: string[];
            required_reviews?: number | null;
            required_status_checks?: string[];
            force_pushes_allowed?: boolean | null;
            note: string;
        };
        RepoSettings: {
            repo: string;
            visibility: string;
            default_branch: string;
            archived: boolean;
            delete_branch_on_merge?: boolean | null;
            allow_auto_merge?: boolean | null;
            secret_scanning?: string | null;
            secret_scanning_push_protection?: string | null;
            dependabot_alerts?: boolean | null;
            dependabot_security_updates?: string | null;
        };
        RepoSettingsChange: {
            delete_branch_on_merge?: boolean | null;
            allow_auto_merge?: boolean | null;
        };
        RepoSettingsDiff: {
            repo: string;
            before: {
                [key: string]: boolean | null;
            };
            after: {
                [key: string]: boolean;
            };
        };
        RepoSettingsPlan: {
            org: string;
            host: string;
            apply: boolean;
            applied: boolean;
            held: boolean;
            repos?: components["schemas"]["RepoSettingsDiff"][];
            skipped?: {
                [key: string]: string;
            };
            errors?: {
                [key: string]: string;
            };
        };
        RepoSettingsRequest: {
            delete_branch_on_merge?: boolean | null;
            allow_auto_merge?: boolean | null;
            repo?: string | null;
            host?: string | null;
            apply: boolean;
        };
        RepositoryKnown: {
            known: boolean;
        };
        RequestApprover: {
            user_id: string;
            name: string;
            rules: string[];
            decision: ("approved" | "rejected") | null;
            eligible: boolean;
        };
        RequestDecision: {
            user_id: string;
            name: string | null;
            decision: "approved" | "rejected";
            note: string | null;
            via: string | null;
            at: string;
        };
        RequestEvent: {
            kind: string;
            at: string;
            status?: string | null;
            outcome?: ("ok" | "failed") | null;
            job?: string | null;
            detail?: string | null;
        };
        RequestPerson: {
            user_id: string;
            name: string;
        };
        ResetPasswordRequest: {
            token: string;
            password: string;
        };
        ResolvedApprover: {
            user_id: string;
            name: string;
            rules: string[];
        };
        RoleInfo: {
            id: string;
            label: string;
            description: string;
            permissions: string[];
            grantable_scopes: string[];
        };
        RollbackPromptView: {
            markdown: string;
        };
        RoutineView: {
            key: string;
            routine_id: string;
            name: string;
            schedule_label: string;
            cron: string;
            state: string;
            autonomy: string;
            app_names: string[];
            skill_names: string[];
            next_run_at: string | null;
            last_run_at: string | null;
            machine: components["schemas"]["Named"];
            online: boolean;
            project: components["schemas"]["Named"];
        };
        Routines: {
            items: components["schemas"]["RoutineView"][];
        };
        RunView: {
            run_id: string;
            status: string;
            task_ids: string[];
            reason: string | null;
            at: string;
        };
        Runs: {
            items: components["schemas"]["RunView"][];
        };
        RuntimeChange: {
            runtime: string;
            mode?: ("automatic" | "manual") | null;
        };
        RuntimeOption: {
            id: string;
            language: string;
            label: string;
            deprecates?: string | null;
        };
        RuntimeSecret: {
            name: string;
            version: number;
            value: string;
        };
        RuntimeSecrets: {
            app_id: string;
            scope: string;
            items: components["schemas"]["RuntimeSecret"][];
        };
        RuntimeTarget: {
            name: string;
            kind: string;
            supported?: components["schemas"]["RuntimeOption"][] | null;
            status: "unset" | "ok" | "unsupported" | "mismatch" | "deprecating";
            checks: components["schemas"]["ReadinessCheck"][];
        };
        RuntimeTokenIssued: {
            id: string;
            name: string;
            scope: string;
            prefix: string;
            created_by: string | null;
            created_at: string;
            last_used_at: string | null;
            last_address: string | null;
            expires_at: string | null;
            allowed_cidrs: string[];
            revoked_at: string | null;
            token: string;
        };
        RuntimeTokenRequest: {
            scope: string;
            name: string;
            expires_in_days?: number | null;
            allowed_cidrs?: string[];
        };
        RuntimeTokenView: {
            id: string;
            name: string;
            scope: string;
            prefix: string;
            created_by: string | null;
            created_at: string;
            last_used_at: string | null;
            last_address: string | null;
            expires_at: string | null;
            allowed_cidrs: string[];
            revoked_at: string | null;
        };
        RuntimeTokens: {
            items: components["schemas"]["RuntimeTokenView"][];
        };
        RuntimeView: {
            language: string;
            configured?: string | null;
            declared?: string | null;
            status: "unset" | "ok" | "unsupported" | "mismatch" | "deprecating";
            options?: components["schemas"]["RuntimeOption"][] | null;
            targets: components["schemas"]["RuntimeTarget"][];
            guarded_targets: string[];
        };
        ScopeDestroyQueued: {
            job: string;
            status: string;
            poll: string;
        };
        ScopeDestroyRequest: {
            target?: string | null;
        };
        ScopeInfo: {
            id: string;
            label: string;
            description: string;
            permissions: string[];
        };
        ScopeHealthPage: {
            items: components["schemas"]["ScopeHealthRow"][];
        };
        ScopeHealthRequest: {
            url?: string | null;
        };
        ScopeHealthRow: {
            name: string;
            state: string;
            configured: boolean;
            url?: string | null;
            status_code?: number | null;
            latency_ms?: number | null;
            detail?: string | null;
            checked_at?: string | null;
        };
        ScopeRequest: {
            name?: string | null;
            kind?: string | null;
            criticality: string;
        };
        ScopeRow: {
            id: string;
            name: string;
            kind: string;
            criticality: string;
            created_at: string;
        };
        ScopeStrategy: {
            id: string;
            supported: boolean;
            native: boolean;
            missing: string[];
            reason?: string | null;
        };
        ScopeSummary: {
            target: string;
            stage?: string | null;
            id: string;
            version: string;
            status: string;
            executor: string;
            stale: boolean;
            started_at?: string | null;
            finished_at?: string | null;
            live_version?: string | null;
            live_at?: string | null;
        };
        Scopes: {
            items: components["schemas"]["ScopeRow"][];
            kinds: string[];
            criticalities: string[];
            default_kind: string;
        };
        SecretPolicyRequest: {
            runtime_token_max_days?: number | null;
        };
        SecretPolicyView: {
            runtime_token_max_days: number | null;
            updated_by: string | null;
            updated_at: string | null;
        };
        SecretRequest: {
            name: string;
            value: string;
            scopes: string[];
        };
        SecretRetry: {
            value?: string | null;
        };
        SecretScopeView: {
            scope: string;
            state: string;
            version: number;
            error: string;
            updated_at: string;
        };
        SecretView: {
            id: string;
            name: string;
            version: number;
            scopes: components["schemas"]["SecretScopeView"][];
            created_by: string | null;
            updated_by: string | null;
            created_at: string;
            updated_at: string;
        };
        SecretWrite: {
            value: string;
            scopes?: string[] | null;
        };
        Secrets: {
            items: components["schemas"]["SecretView"][];
        };
        SecurityFilters: {
            all: number;
            prod: number;
            fixable: number;
            fixed: number;
        };
        SecurityFixQueued: {
            job_id?: string | null;
            pull_request?: components["schemas"]["FixPullRequest"] | null;
        };
        SecurityFixRequest: {
            app_id: string;
        };
        SecurityRef: {
            kind: "branch" | "scope";
            name: string;
            version?: string | null;
        };
        SecurityScanQueued: {
            jobs: string[];
        };
        SecurityScanState: {
            scanning: boolean;
            scanned_at?: string | null;
        };
        SecuritySummary: {
            critical: number;
            high: number;
            medium: number;
            low: number;
            total: number;
            in_production: number;
            fixable: number;
            median_days_to_fix?: number | null;
        };
        SecurityTrend: {
            weeks: components["schemas"]["SecurityWeek"][];
        };
        SecurityWeek: {
            start: string;
            opened: number;
            fixed: number;
        };
        ServiceAudit: {
            service: string;
            ok: boolean;
            imported: boolean;
            error?: string | null;
            levels?: {
                [key: string]: string[];
            };
            live: number;
            wanted: number;
            drift?: components["schemas"]["Change"][];
            members_without_account?: string[];
            outside_accounts?: string[];
        };
        ServiceEnable: {
            provider?: string | null;
        };
        ServiceKindView: {
            kind: string;
            name: string;
            description: string;
            providers: string[];
        };
        ServiceRequest: {
            name: string;
            provider?: string | null;
            source?: components["schemas"]["SourceSpec"] | string | null;
        };
        SessionChange: {
            status?: ("running" | "waiting") | null;
            title?: string | null;
            branch?: string | null;
            issue?: string | null;
        };
        SessionClose: {
            status: "done" | "cancelled" | "failed";
            summary?: string | null;
            closed_at?: string | null;
        };
        SessionOut: {
            id: string;
            token: string;
            cookie: string;
            expires_at: string;
            created_at: string;
            updated_at: string;
            ip_address?: string | null;
            user_agent?: string | null;
            active_organization_id?: string | null;
        };
        SessionPage: {
            items: components["schemas"]["SessionView"][];
            total: number;
            page: number;
            per: number;
            can_write: boolean;
        };
        SessionRequest: {
            provider: string;
            title: string;
            model?: string | null;
            issue?: string | null;
            branch?: string | null;
            repository?: string | null;
            started_at?: string | null;
        };
        SessionView: {
            id: string;
            project_id: string | null;
            app_id: string | null;
            actor_id: string | null;
            actor_name: string | null;
            provider: string;
            model: string | null;
            issue: string | null;
            branch: string | null;
            repository?: string | null;
            title: string;
            status: string;
            summary: string | null;
            created_at: string;
            updated_at: string;
            closed_at: string | null;
            proposal_id?: string | null;
            app_removed?: boolean;
        };
        Sessions: {
            items: components["schemas"]["SessionView"][];
            can_write: boolean;
        };
        SignInRequest: {
            email: string;
            password: string;
            ip_address?: string | null;
            user_agent?: string | null;
        };
        SignUpRequest: {
            name: string;
            email: string;
            password: string;
            invitation_id?: string | null;
            setup_token?: string | null;
        };
        Signed: {
            user: components["schemas"]["UserOut"];
            session: components["schemas"]["SessionOut"];
        };
        SmtpOut: {
            configured: boolean;
        };
        SourceCredentials: {
            kind?: string | null;
            token?: string | null;
            username?: string | null;
            base_url?: string | null;
            author_name?: string | null;
            author_email?: string | null;
            owner?: string | null;
        };
        SourceSpec: {
            name: string;
            url: string;
            ref: string;
            credentials?: components["schemas"]["SourceCredentials"] | null;
            organization_id?: string | null;
        };
        SourceStatus: {
            name: string;
            url: string;
            ref: string;
            ok: boolean;
            error?: string | null;
            projects: number;
            clouds: number;
            services: number;
        };
        SourcesRequest: {
            sources: components["schemas"]["SourceSpec"][];
        };
        StageView: {
            stage: string;
            status: string;
            at: string;
        };
        StartBranchRequest: {
            kind: string;
            code: string;
            slug?: string | null;
            push: boolean;
            credentials?: components["schemas"]["SourceCredentials"] | null;
        };
        StepRow: {
            id: string;
            position: number;
            kind: string;
            params: {
                [key: string]: unknown;
            };
            status: string;
            attempts: number;
            job_id?: string | null;
            not_before?: string | null;
            started_at?: string | null;
            finished_at?: string | null;
            result?: {
                [key: string]: unknown;
            } | null;
            target_percent?: number | null;
        };
        StepView: {
            step_id: string;
            app_name: string;
            title: string;
            tool?: string | null;
            effect: string;
            status: string;
            output?: string | null;
            error?: string | null;
            at: string;
        };
        StrategyRow: {
            id: string;
            label: string;
            description: string;
            config_schema: {
                [key: string]: unknown;
            };
            needs: string[];
        };
        SyncDevelopPreview: {
            dry_run: boolean;
            stable?: string | null;
            develop: boolean;
            mode: "auto" | "manual";
            behind: components["schemas"]["MissingCommit"][];
            branch?: string | null;
            open?: components["schemas"]["BackMergeView"] | null;
            job?: string | null;
            poll?: string | null;
        };
        SyncDevelopRequest: {
            dry_run: boolean;
        };
        TargetRow: {
            name: string;
            kind: string;
            run_by: string;
            stages: string[];
            workflow?: string | null;
            job?: string | null;
        };
        TaskDetail: {
            key: string;
            task_id: string;
            title: string;
            status: string;
            stage: string | null;
            source: components["schemas"]["TaskSourceView"];
            machine: components["schemas"]["Named"];
            project: components["schemas"]["Named"];
            app_name: string;
            started_at: string;
            finished_at: string | null;
            elapsed_seconds: number;
            links: components["schemas"]["TaskLinksView"];
            summary: string | null;
            detail: "status" | "logs";
            stages: components["schemas"]["StageView"][];
            steps: components["schemas"]["StepView"][];
        };
        TaskLinksView: {
            issue_url?: string | null;
            pull_request_url?: string | null;
        };
        TaskPage: {
            items: components["schemas"]["TaskView"][];
            next_cursor?: string | null;
        };
        TaskSourceView: {
            kind: string;
            routine_key?: string | null;
        };
        TaskView: {
            key: string;
            task_id: string;
            title: string;
            status: string;
            stage: string | null;
            source: components["schemas"]["TaskSourceView"];
            machine: components["schemas"]["Named"];
            project: components["schemas"]["Named"];
            app_name: string;
            started_at: string;
            finished_at: string | null;
            elapsed_seconds: number;
            links: components["schemas"]["TaskLinksView"];
            summary: string | null;
            detail: "status" | "logs";
        };
        TeamMemberAdd: {
            user_id: string;
            role: string;
        };
        TeamMemberRole: {
            role: string;
        };
        TeamMemberRow: {
            userId: string;
            name: string;
            email?: string | null;
            role: string;
            role_label: string;
        };
        TeamRole: {
            id: string;
            name: string;
            role: string;
            role_label: string;
        };
        TeamRow: {
            id: string;
            name: string;
            slug: string;
            description?: string | null;
            oncall?: string | null;
            support_name?: string | null;
            support_url?: string | null;
            members: components["schemas"]["TeamMemberRow"][];
            projects: components["schemas"]["Named"][];
        };
        TeamSeat: {
            team_id: string;
            role: string;
        };
        TeamUpdate: {
            name: string;
            description: string | null;
            oncall?: string | null;
            support_name?: string | null;
            support_url?: string | null;
        };
        TemplateSourceRow: {
            id: string;
            name: string;
            url: string;
            ref: string;
            source_host_id?: string | null;
            created_at: string;
        };
        TestEmailOut: {
            sent: boolean;
            to: string;
            error?: string | null;
        };
        Timeline: {
            release: components["schemas"]["ReleaseRow"];
            previous?: components["schemas"]["ReleaseRow"] | null;
            pull_requests: components["schemas"]["PullRequestRow"][];
            ci_runs: components["schemas"]["CiRunRow"][];
            deployments: components["schemas"]["DeploymentRow"][];
        };
        TimezoneSetting: {
            timezone: string;
        };
        TokenClaimsOut: {
            id: string;
            user: components["schemas"]["UserOut"];
            organization?: components["schemas"]["OrganizationOut"] | null;
            organizations: components["schemas"]["OrganizationOut"][];
            all_organizations: boolean;
            scope: string[];
            project_id?: string | null;
            app_id?: string | null;
            role?: string | null;
        };
        TokenClientOut: {
            name: string;
            first_seen_at: string;
            last_seen_at: string;
        };
        TokenIssued: {
            id: string;
            token: string;
            token_type: string;
            scope: string[];
            expires_at: string;
            organization?: {
                [key: string]: unknown;
            } | null;
            organizations?: {
                [key: string]: unknown;
            }[] | null;
            project?: components["schemas"]["Named"] | null;
            app?: components["schemas"]["app__schemas__common__AppRef"] | null;
        };
        TokenOut: {
            id: string;
            name: string;
            scope: string[];
            organization?: components["schemas"]["Named"] | null;
            project?: components["schemas"]["Named"] | null;
            app?: components["schemas"]["Named"] | null;
            created_at: string;
            expires_at: string;
            last_used_at?: string | null;
            clients: components["schemas"]["TokenClientOut"][];
        };
        Traffic: {
            current_version?: string | null;
            new_version?: string | null;
            current_percent: number;
            new_percent: number;
            current_release?: string | null;
            new_release?: string | null;
            observed: boolean;
            first_deploy: boolean;
            at?: string | null;
            step?: number | null;
        };
        UserOut: {
            id: string;
            name: string;
            email: string;
            image?: string | null;
            must_change_password: boolean;
        };
        ValidationError: {
            loc: (string | number)[];
            msg: string;
            type: string;
            input?: unknown;
            ctx?: Record<string, never>;
        };
        VerifyLoginCallback: {
            origin?: string | null;
            code: string;
            state: string;
        };
        VerifyLoginStart: {
            origin?: string | null;
        };
        VerifyLoginStarted: {
            url: string;
        };
        VerifyTokenRequest: {
            token: string;
            client?: string | null;
        };
        Version: {
            version: string;
            api: string;
            ready: boolean;
            database?: string | null;
        };
        VersionUpload: {
            version: string;
            changelog: string;
            targets?: string[];
            content: string;
            sha256?: string | null;
        };
        VersionView: {
            id: string;
            version: string;
            changelog: string;
            targets: string[];
            manifest: {
                [key: string]: unknown;
            };
            sha256: string;
            size: number;
            quality_score: number | null;
            quality_report: {
                [key: string]: unknown;
            };
            ruleset_version: string | null;
            created_by: string | null;
            created_at: string;
            yanked_at: string | null;
        };
        Visibility: "organization" | "project" | "app" | "official";
        Vulnerability: {
            id: string;
            aliases: string[];
            package: string;
            ecosystem: string;
            versions: string[];
            severity: "critical" | "high" | "medium" | "low" | "unknown";
            cvss?: number | null;
            summary: string;
            direct: boolean;
            scope: "runtime" | "dev" | "unknown";
            fixed_in?: string | null;
            in_production: boolean;
            first_seen: string;
            accepted_risk?: components["schemas"]["AcceptedRiskView"] | null;
            status: "open" | "fix_merged" | "released" | "fixed";
            fixed_at?: string | null;
            apps: components["schemas"]["VulnerableApp"][];
            references: string[];
        };
        VulnerableApp: {
            app_id: string;
            name: string;
            status: "open" | "fix_merged" | "released" | "fixed";
            release?: string | null;
            deploy_to: string[];
            refs: components["schemas"]["SecurityRef"][];
            path: string[];
            fix_pr?: components["schemas"]["FixPullRequest"] | null;
        };
        WebhookInfo: {
            url: string;
            configured: boolean;
            kind: string;
            shared: boolean;
        };
        WebhookReceived: {
            event: string;
            repo?: string | null;
            queued: string[];
        };
        WebhookSecret: {
            url: string;
            secret: string;
            kind: string;
            shared_with: number;
            previous_valid_until?: string | null;
        };
        Who: {
            person?: components["schemas"]["PersonOut"] | null;
            service?: string | null;
            grants?: components["schemas"]["GrantRow"][];
            drift?: components["schemas"]["Change"][];
            errors?: string[];
        };
        app__schemas__common__AppRef: {
            id: string;
            name: string;
            registry_id: string;
        };
        app__schemas__insights__AppRef: {
            app_id: string;
            app: string;
            project_id: string;
            project: string;
        };
        app__schemas__projects__SyncRequest: {
            credentials?: components["schemas"]["SourceCredentials"] | null;
            reset: boolean;
        };
        app__schemas__service_access__SyncRequest: {
            service?: string | null;
            apply: boolean;
            reimport: boolean;
            links?: {
                [key: string]: {
                    [key: string]: string;
                };
            } | null;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    status_api_auth_status_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AuthStatus"];
                };
            };
        };
    };
    sign_up_api_auth_sign_up_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SignUpRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Signed"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sign_in_api_auth_sign_in_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SignInRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Signed"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sign_out_api_auth_sign_out_post: {
        parameters: {
            query?: never;
            header?: {
                "x-session-token"?: string | null;
                "x-session-cookie"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    session_api_auth_session_get: {
        parameters: {
            query?: never;
            header?: {
                "x-session-token"?: string | null;
                "x-session-cookie"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["IdentityOut"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_active_organization_api_auth_session_organization_post: {
        parameters: {
            query?: never;
            header?: {
                "x-session-token"?: string | null;
                "x-session-cookie"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ActiveOrganizationRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["IdentityOut"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sessions_api_auth_sessions_get: {
        parameters: {
            query?: {
                page?: number | null;
                per?: number;
            };
            header?: {
                "x-session-token"?: string | null;
                "x-session-cookie"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BrowserSessionOut"][] | components["schemas"]["Page_BrowserSessionOut_"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    revoke_session_api_auth_sessions__id__delete: {
        parameters: {
            query?: never;
            header?: {
                "x-session-token"?: string | null;
                "x-session-cookie"?: string | null;
            };
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    forgot_api_auth_password_forgot_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ForgotPasswordRequest"];
            };
        };
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reset_api_auth_password_reset_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ResetPasswordRequest"];
            };
        };
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_api_auth_password_change_post: {
        parameters: {
            query?: never;
            header?: {
                "x-session-token"?: string | null;
                "x-session-cookie"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChangePasswordRequest"];
            };
        };
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    start_api_auth_google_start_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["GoogleStartRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GoogleStartOut"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    callback_api_auth_google_callback_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["GoogleCallbackRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GoogleSigned"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_organization_api_auth_organizations_post: {
        parameters: {
            query?: never;
            header?: {
                "x-session-token"?: string | null;
                "x-session-cookie"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateOrganizationRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrganizationOut"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_member_api_auth_members_post: {
        parameters: {
            query?: never;
            header?: {
                "x-session-token"?: string | null;
                "x-session-cookie"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AddMemberRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MemberAdded"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    open_invitation_api_auth_invitations__id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OpenInvitation"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    accept_invitation_api_auth_invitations__id__accept_post: {
        parameters: {
            query?: never;
            header?: {
                "x-session-token"?: string | null;
                "x-session-cookie"?: string | null;
            };
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrganizationOut"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    verify_login_api_auth_invitations__id__verify_post: {
        parameters: {
            query?: never;
            header?: {
                "x-session-token"?: string | null;
                "x-session-cookie"?: string | null;
            };
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["VerifyLoginStart"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VerifyLoginStarted"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    verify_login_callback_api_auth_invitations__id__verify_callback_post: {
        parameters: {
            query?: never;
            header?: {
                "x-session-token"?: string | null;
                "x-session-cookie"?: string | null;
            };
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["VerifyLoginCallback"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrganizationOut"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    device_code_api_auth_device_code_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DeviceCodeRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeviceCodeOut"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    device_token_api_auth_device_token_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DeviceTokenRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeviceTokenOut"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    device_request_api_auth_device_get: {
        parameters: {
            query: {
                user_code: string;
            };
            header?: {
                "x-session-token"?: string | null;
                "x-session-cookie"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeviceRequestOut"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    device_approve_api_auth_device_approve_post: {
        parameters: {
            query?: never;
            header?: {
                "x-session-token"?: string | null;
                "x-session-cookie"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DeviceDecision"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeviceDecisionOut"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    device_deny_api_auth_device_deny_post: {
        parameters: {
            query?: never;
            header?: {
                "x-session-token"?: string | null;
                "x-session-cookie"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DeviceDecision"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeviceDecisionOut"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    tokens_api_auth_tokens_get: {
        parameters: {
            query?: {
                organization_id?: string | null;
                page?: number | null;
                per?: number;
            };
            header?: {
                "x-session-token"?: string | null;
                "x-session-cookie"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TokenOut"][] | components["schemas"]["Page_TokenOut_"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    issue_token_api_auth_tokens_post: {
        parameters: {
            query?: never;
            header?: {
                "x-session-token"?: string | null;
                "x-session-cookie"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["IssueTokenRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TokenIssued"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    revoke_token_api_auth_tokens__id__delete: {
        parameters: {
            query?: never;
            header?: {
                "x-session-token"?: string | null;
                "x-session-cookie"?: string | null;
            };
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    verify_token_api_auth_tokens_verify_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["VerifyTokenRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TokenClaimsOut"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    me_api_v1_me_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Me"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    access_api_v1_access_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AccessCatalog"];
                };
            };
        };
    };
    organizations_api_v1_organizations_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrganizationRow"][];
                };
            };
        };
    };
    teams_api_v1_teams_get: {
        parameters: {
            query?: {
                page?: number | null;
                per?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TeamRow"][] | components["schemas"]["Page_TeamRow_"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_team_api_v1_teams_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateTeamRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Created"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    members_api_v1_members_get: {
        parameters: {
            query?: {
                page?: number | null;
                per?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MemberRow"][] | components["schemas"]["Page_MemberRow_"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_member_to_team_api_v1_teams__team_id__members_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                team_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TeamMemberAdd"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Ok"];
                };
            };
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalHeld"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_team_member_role_api_v1_teams__team_id__members__user_id__put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                team_id: string;
                user_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TeamMemberRole"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Ok"];
                };
            };
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalHeld"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_team_member_api_v1_teams__team_id__members__user_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                team_id: string;
                user_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalHeld"];
                };
            };
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_member_api_v1_members__user_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                user_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_member_api_v1_members__user_id__patch: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                user_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MemberUpdate"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Ok"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_team_api_v1_teams__team_id__put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                team_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TeamUpdate"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_team_api_v1_teams__team_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                team_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    leave_organization_api_v1_organization_leave_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    invitations_api_v1_invitations_get: {
        parameters: {
            query?: {
                page?: number | null;
                per?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InvitationRow"][] | components["schemas"]["Page_InvitationRow_"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    invite_api_v1_invitations_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InviteRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InvitationRow"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    resend_invitation_api_v1_invitations__id__resend_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InvitationRow"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    cancel_invitation_api_v1_invitations__id__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    audit_events_api_v1_audit_events_get: {
        parameters: {
            query?: {
                page?: number;
                per?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Page_AuditEventRow_"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    rename_organization_api_v1_organization_patch: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OrganizationUpdate"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrganizationInfo"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    git_author_api_v1_settings_git_author_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GitAuthor"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_git_author_api_v1_settings_git_author_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["GitAuthor"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GitAuthor"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    back_merge_mode_api_v1_settings_back_merge_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BackMergeSetting"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_back_merge_mode_api_v1_settings_back_merge_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BackMergeSetting"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BackMergeSetting"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    timezone_api_v1_settings_timezone_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TimezoneSetting"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_timezone_api_v1_settings_timezone_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TimezoneSetting"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TimezoneSetting"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_organization_api_v1_organizations__organization_id__delete: {
        parameters: {
            query?: {
                confirm?: string | null;
                repositories?: boolean;
                cloud?: boolean;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                organization_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Removed"];
                };
            };
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ai_settings_api_v1_settings_ai_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiSettingsView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_ai_settings_api_v1_settings_ai_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AiSettingsUpdate"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiSettingsView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_ai_key_api_v1_settings_ai_key_delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiSettingsView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    start_ai_task_api_v1_projects__project_id__apps__app_id__ai__task__post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                task: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AiTaskRequest"];
            };
        };
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiTaskStarted"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ai_task_job_api_v1_projects__project_id__apps__app_id__ai_jobs__job_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                job_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiTaskJob"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    template_sources_api_v1_template_sources_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TemplateSourceRow"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_template_source_api_v1_template_sources_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AddTemplateSource"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TemplateSourceRow"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_template_source_api_v1_template_sources__id__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    hosts_api_v1_hosts_get: {
        parameters: {
            query?: {
                page?: number | null;
                per?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HostRow"][] | components["schemas"]["Page_HostRow_"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_host_api_v1_hosts_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AddHostRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HostRow"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_host_api_v1_hosts__host_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                host_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    rotate_host_token_api_v1_hosts__host_id__token_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                host_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["HostTokenRequest"];
            };
        };
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_host_owner_api_v1_hosts__host_id__owner_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                host_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["HostOwnerRequest"];
            };
        };
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    host_access_api_v1_hosts__host_id__access_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                host_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    receive_app_api_v1_webhooks_github_app_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebhookReceived"];
                };
            };
        };
    };
    receive_api_v1_webhooks__host_id__post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                host_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebhookReceived"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    webhook_api_v1_hosts__host_id__webhook_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                host_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebhookInfo"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    rotate_webhook_api_v1_hosts__host_id__webhook_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                host_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebhookSecret"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_webhook_api_v1_oauth_apps_github_webhook_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebhookInfo"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    rotate_app_webhook_api_v1_oauth_apps_github_webhook_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["WebhookSecret"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ci_hosts_api_v1_ci_hosts_get: {
        parameters: {
            query?: {
                page?: number | null;
                per?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CiHostRow"][] | components["schemas"]["Page_CiHostRow_"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_ci_host_api_v1_ci_hosts_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AddCiHostRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CiHostRow"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_ci_host_api_v1_ci_hosts__host_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                host_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    test_ci_host_api_v1_ci_hosts__host_id__test_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                host_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ci_activity_api_v1_ci_hosts_activity_get: {
        parameters: {
            query?: {
                page?: number | null;
                per?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CiActivity"] | components["schemas"]["CiActivityPage"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    oauth_apps_api_v1_oauth_apps_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OAuthAppRow"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_oauth_app_api_v1_oauth_apps__provider__put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                provider: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OAuthAppRequest"];
            };
        };
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    clear_oauth_app_api_v1_oauth_apps__provider__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                provider: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    oauth_start_api_v1_oauth__provider__start_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                provider: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OAuthStartRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OAuthStarted"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    oauth_callback_api_v1_oauth__provider__callback_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                provider: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OAuthCallbackRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OAuthFinished"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    disconnect_oauth_host_api_v1_oauth__provider__hosts__login__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                provider: string;
                login: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    github_install_api_v1_oauth_github_install_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["OAuthStartRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OAuthStarted"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    github_installations_api_v1_integrations_github_installations_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InstallationRow"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    github_installations_version_api_v1_integrations_github_installations_version_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InstallationsVersion"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    github_manifest_api_v1_oauth_github_manifest_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["GitHubAppManifestRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Manifest"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    github_manifest_callback_api_v1_oauth_github_manifest_callback_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ManifestCallbackRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OAuthFinished"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    connections_api_v1_connections_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConnectionRow"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    disconnect_api_v1_connections__kind__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                kind: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    projects_api_v1_projects_get: {
        parameters: {
            query?: {
                page?: number | null;
                per?: number;
                ci?: boolean;
                archived?: "exclude" | "include" | "only";
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectRow"][] | components["schemas"]["Page_ProjectRow_"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_project_api_v1_projects_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CreateProjectRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Created"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    project_api_v1_projects__project_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectRow"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_project_api_v1_projects__project_id__delete: {
        parameters: {
            query?: {
                repositories?: boolean;
                cloud?: boolean;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Removed"];
                };
            };
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Removed"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    project_context_prompt_api_v1_projects__project_id__context_prompt_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BriefView"];
                    "text/markdown": unknown;
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_project_api_v1_projects__project_id__archived_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Archived"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectRow"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_project_team_api_v1_projects__project_id__team_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProjectTeam"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Ok"];
                };
            };
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalHeld"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    repository_known_api_v1_repositories_known_get: {
        parameters: {
            query: {
                repository: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepositoryKnown"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_apps_api_apps_get_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppRow"][];
                };
            };
        };
    };
    add_app_api_v1_projects__project_id__apps_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AddAppToProject"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppAdded"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    init_app_api_v1_projects__project_id__apps_init_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InitAppInProject"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppInitialized"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_detail_api_apps__id__get_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppDetail"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_app_api_v1_projects__project_id__apps__app_id__delete: {
        parameters: {
            query?: {
                repository?: boolean;
                cloud?: boolean;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Removed"];
                };
            };
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Removed"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    archive_app_api_v1_projects__project_id__apps__app_id__archived_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Archived"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppInProject"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_removal_api_v1_projects__project_id__apps__app_id__removal_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppRemoval"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    move_apps_api_v1_apps_move_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MoveAppsRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppsMoved"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    move_app_api_v1_apps__app_id__move_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MoveAppRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppsMoved"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_app_host_api_v1_projects__project_id__apps__app_id__host_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AppHostRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppHostRequest"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    releases_api_v1_projects__project_id__apps__app_id__releases_get: {
        parameters: {
            query?: {
                page?: number;
                per?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReleasePage"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    pull_requests_api_v1_projects__project_id__apps__app_id__pull_requests_get: {
        parameters: {
            query?: {
                page?: number;
                per?: number;
                head?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PullRequestPage"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sync_imports_api_v1_projects__project_id__apps__app_id__imports_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Imports"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_context_prompt_api_v1_projects__project_id__apps__app_id__context_prompt_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BriefView"];
                    "text/markdown": unknown;
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_view_api_v1_projects__project_id__apps__app_id__view_get: {
        parameters: {
            query?: {
                commits?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppScreen"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ci_runs_api_v1_projects__project_id__apps__app_id__ci_get: {
        parameters: {
            query?: {
                page?: number;
                per?: number;
                ref?: string[] | null;
                sha?: string[] | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
                source?: string | null;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CiRuns"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    link_ci_api_v1_projects__project_id__apps__app_id__ci_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CiLinkRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CiLink"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sync_ci_api_v1_projects__project_id__apps__app_id__ci_sync_post: {
        parameters: {
            query?: {
                page?: number;
                per?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
                source?: string | null;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CiRuns"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    start_ci_api_v1_projects__project_id__apps__app_id__ci_run_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CiStartRequest"];
            };
        };
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CiStarted"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    pipeline_runs_api_v1_projects__project_id__apps__app_id__ci_runs_get: {
        parameters: {
            query?: {
                job?: string | null;
                status?: string | null;
                limit?: number;
                page?: number | null;
                per?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CiPipelines"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    pipeline_queue_api_v1_projects__project_id__apps__app_id__ci_queue_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CiHostActivity"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    deploy_runs_api_v1_projects__project_id__apps__app_id__ci_deploy_runs_get: {
        parameters: {
            query: {
                version: string;
                stage?: string | null;
                since?: string | null;
                until?: string | null;
                url?: string[];
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CiDeployRuns"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    pipeline_checks_api_v1_projects__project_id__apps__app_id__ci_checks_get: {
        parameters: {
            query?: {
                ref?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CiChecks"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    pipeline_run_api_v1_projects__project_id__apps__app_id__ci_runs__number__get: {
        parameters: {
            query?: {
                job?: string;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                number: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CiRunDetail"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    cancel_pipeline_run_api_v1_projects__project_id__apps__app_id__ci_runs__number__cancel_post: {
        parameters: {
            query?: {
                job?: string;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                number: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CiRunAction"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    retry_pipeline_run_api_v1_projects__project_id__apps__app_id__ci_runs__number__retry_post: {
        parameters: {
            query?: {
                job?: string;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                number: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CiRunAction"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    pipeline_log_api_v1_projects__project_id__apps__app_id__ci_runs__number__log_get: {
        parameters: {
            query?: {
                job?: string;
                start?: number;
                node?: string | null;
                tail?: boolean;
                before?: number | null;
                limit?: number | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                number: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CiLogChunk"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    pipeline_fix_prompt_api_v1_projects__project_id__apps__app_id__ci_runs__number__prompt_get: {
        parameters: {
            query?: {
                job?: string;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                number: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CiFixPromptView"];
                    "text/markdown": unknown;
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    pipeline_log_download_api_v1_projects__project_id__apps__app_id__ci_runs__number__log_download_get: {
        parameters: {
            query?: {
                job?: string;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                number: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    pipeline_tests_api_v1_projects__project_id__apps__app_id__ci_runs__number__tests_get: {
        parameters: {
            query?: {
                job?: string;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                number: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CiTests"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    pipeline_artifacts_api_v1_projects__project_id__apps__app_id__ci_runs__number__artifacts_get: {
        parameters: {
            query?: {
                job?: string;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                number: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CiArtifacts"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    pipeline_artifact_api_v1_projects__project_id__apps__app_id__ci_runs__number__artifacts_download_get: {
        parameters: {
            query: {
                path: string;
                job?: string;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                number: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    deployments_api_v1_projects__project_id__apps__app_id__deployments_get: {
        parameters: {
            query?: {
                page?: number | null;
                per?: number;
                limit?: number | null;
                stage?: string | null;
                target?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Deployments"] | components["schemas"]["DeploymentsPage"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    record_deployment_api_v1_projects__project_id__apps__app_id__deployments_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RecordDeploymentRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeploymentRow"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sync_deployments_api_v1_projects__project_id__apps__app_id__deployments_sync_post: {
        parameters: {
            query?: {
                limit?: number | null;
                stage?: string | null;
                target?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Deployments"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    deploy_fix_prompt_api_v1_projects__project_id__apps__app_id__deployments__deployment_id__prompt_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                deployment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeployFixPromptView"];
                    "text/markdown": unknown;
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    deploy_strategies_api_v1_deploy_strategies_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeployStrategies"];
                };
            };
        };
    };
    scope_strategies_api_v1_projects__project_id__apps__app_id__scopes__scope__strategies_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                scope: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScopeStrategy"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    steps_of_deployments_api_v1_projects__project_id__apps__app_id__deployments_steps_get: {
        parameters: {
            query?: {
                deployment_id?: string[];
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: components["schemas"]["StepRow"][];
                    };
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    deployment_steps_api_v1_projects__project_id__apps__app_id__deployments__deployment_id__steps_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                deployment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["StepRow"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    deployment_events_api_v1_projects__project_id__apps__app_id__deployments__deployment_id__events_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                deployment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeploymentEventRow"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    promote_deployment_api_v1_projects__project_id__apps__app_id__deployments__deployment_id__promote_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                deployment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeploymentControl"];
                };
            };
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeploymentControl"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    pause_deployment_api_v1_projects__project_id__apps__app_id__deployments__deployment_id__pause_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                deployment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeploymentControl"];
                };
            };
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeploymentControl"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    resume_deployment_api_v1_projects__project_id__apps__app_id__deployments__deployment_id__resume_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                deployment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeploymentControl"];
                };
            };
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeploymentControl"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    abort_deployment_api_v1_projects__project_id__apps__app_id__deployments__deployment_id__abort_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                deployment_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeploymentControl"];
                };
            };
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeploymentControl"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    readiness_api_v1_projects__project_id__apps__app_id__releases__tag__readiness_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                tag: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReadinessRow"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    check_readiness_api_v1_projects__project_id__apps__app_id__releases__tag__readiness_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                tag: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReadinessRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReadinessQueued"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    readiness_prompt_api_v1_projects__project_id__apps__app_id__releases__tag__readiness_prompt_get: {
        parameters: {
            query?: {
                stage?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                tag: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReadinessPromptView"];
                    "text/markdown": unknown;
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    apply_release_notes_api_v1_projects__project_id__apps__app_id__releases__tag__notes_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                tag: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReleaseNotesApply"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReleaseNotesApplied"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    scopes_api_v1_projects__project_id__apps__app_id__scopes_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Scopes"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_scope_api_v1_projects__project_id__apps__app_id__scopes_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ScopeRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Scopes"];
                };
            };
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalHeld"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    scopes_health_api_v1_projects__project_id__apps__app_id__scopes_health_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScopeHealthPage"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_scope_health_check_api_v1_projects__project_id__apps__app_id__scopes__name__health_check_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                name: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ScopeHealthRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScopeHealthPage"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_scope_api_v1_projects__project_id__apps__app_id__scopes__name__put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                name: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ScopeRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Scopes"];
                };
            };
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalHeld"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_scope_api_v1_projects__project_id__apps__app_id__scopes__name__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                name: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalHeld"];
                };
            };
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    destroy_scope_api_v1_projects__project_id__apps__app_id__scopes__name__destroy_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                name: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["ScopeDestroyRequest"] | null;
            };
        };
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ScopeDestroyQueued"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    deploy_targets_api_v1_projects__project_id__apps__app_id__deploy_targets_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeployTargetList"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_deploy_target_api_v1_projects__project_id__apps__app_id__deploy_targets_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DeployTargetRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeployTargetList"];
                };
            };
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalHeld"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    rollback_prompt_api_v1_projects__project_id__apps__app_id__deploy_targets__name__rollback_prompt_get: {
        parameters: {
            query?: {
                stage?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                name: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RollbackPromptView"];
                    "text/markdown": unknown;
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    migrate_name_api_v1_projects__project_id__apps__app_id__deploy_targets__name__migrate_name_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                name: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MigrateNameRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NameMoveView"];
                };
            };
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NameMoveView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    apply_overlay_api_v1_projects__project_id__apps__app_id__deploy_targets__name__overlay_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                name: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeployTargetList"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_deploy_target_api_v1_projects__project_id__apps__app_id__deploy_targets__name__put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                name: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DeployTargetRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeployTargetList"];
                };
            };
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalHeld"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_deploy_target_api_v1_projects__project_id__apps__app_id__deploy_targets__name__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                name: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalHeld"];
                };
            };
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_runs_api_v1_projects__project_id__apps__app_id__change_runs_get: {
        parameters: {
            query?: {
                limit?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChangeRunList"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    start_change_run_api_v1_projects__project_id__apps__app_id__change_runs_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChangeRunRequest"];
            };
        };
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChangeRunView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_run_api_v1_projects__project_id__apps__app_id__change_runs__run_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                run_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChangeRunView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    merge_change_run_api_v1_projects__project_id__apps__app_id__change_runs__run_id__merge_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                run_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChangeMergeRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChangeMerge"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_flow_api_v1_settings_change_flow_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChangeFlowSetting"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_change_flow_api_v1_settings_change_flow_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChangeFlowSetting"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChangeFlowSetting"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    runtime_api_v1_projects__project_id__apps__app_id__runtime_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RuntimeView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_runtime_api_v1_projects__project_id__apps__app_id__runtime_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RuntimeChange"];
            };
        };
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ChangeRunView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    observe_api_v1_projects__project_id__apps__app_id__observe__signal__get: {
        parameters: {
            query: {
                scope: string;
                since?: number | null;
                limit?: number | null;
                filter?: string | null;
                after?: number | null;
                metric?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                signal: "logs" | "traces" | "alerts" | "metrics";
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ObserveView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    adoption_api_v1_projects__project_id__adoption_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AdoptionRow"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    install_api_v1_projects__project_id__install_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProjectInstallRequest"];
            };
        };
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InstallQueued"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    install_plan_api_v1_projects__project_id__install_plan_get: {
        parameters: {
            query?: {
                job?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectInstallPlan"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    adoption_prompt_api_v1_projects__project_id__adoption__app_id__prompt_get: {
        parameters: {
            query?: {
                job?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BriefView"];
                    "text/markdown": unknown;
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    start_ai_fix_api_v1_projects__project_id__apps__app_id__ai_fix_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AiFixRequest"];
            };
        };
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiFixQueued"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ai_fix_run_api_v1_projects__project_id__apps__app_id__ai_fix__job_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                job_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiFixRunView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ai_fix_transcript_api_v1_projects__project_id__apps__app_id__ai_fix__job_id__transcript_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                job_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiFixTranscript"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    cancel_ai_fix_api_v1_projects__project_id__apps__app_id__ai_fix__job_id__cancel_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                job_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AiFixRunView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    back_merge_api_v1_projects__project_id__apps__app_id__back_merge_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BackMergeState"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sync_develop_api_v1_projects__project_id__apps__app_id__sync_develop_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SyncDevelopRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SyncDevelopPreview"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    branch_status_api_v1_projects__project_id__apps__app_id__branch_status_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BranchStatus"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    prune_app_branches_api_v1_projects__project_id__apps__app_id__branches_prune_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PruneRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Prune"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    prune_organization_branches_api_v1_branches_prune_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PruneRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Prune"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_project_context_api_v1_projects__project_id__context_get: {
        parameters: {
            query?: {
                q?: string | null;
                tag?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Entries"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_project_context_api_v1_projects__project_id__context_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EntryRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EntryView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_project_context_api_v1_projects__project_id__context__entry_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                entry_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EntryView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_project_context_api_v1_projects__project_id__context__entry_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                entry_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_project_context_api_v1_projects__project_id__context__entry_id__patch: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                entry_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EntryChange"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EntryView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_app_context_api_v1_projects__project_id__apps__app_id__context_get: {
        parameters: {
            query?: {
                q?: string | null;
                tag?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Entries"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_app_context_api_v1_projects__project_id__apps__app_id__context_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EntryRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EntryView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_app_context_proposals_api_v1_projects__project_id__apps__app_id__context_proposals_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Proposals"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_app_context_proposal_api_v1_projects__project_id__apps__app_id__context_proposals__entry_id__save_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                entry_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EntryChange"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EntryView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    discard_app_context_proposal_api_v1_projects__project_id__apps__app_id__context_proposals__entry_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                entry_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_app_context_api_v1_projects__project_id__apps__app_id__context__entry_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                entry_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EntryView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_app_context_api_v1_projects__project_id__apps__app_id__context__entry_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                entry_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_app_context_api_v1_projects__project_id__apps__app_id__context__entry_id__patch: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                entry_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EntryChange"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EntryView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_agent_sessions_api_v1_projects__project_id__apps__app_id__agent_sessions_get: {
        parameters: {
            query?: {
                status?: string | null;
                actor?: string | null;
                limit?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Sessions"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_agent_session_api_v1_projects__project_id__apps__app_id__agent_sessions_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SessionRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SessionView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_agent_session_api_v1_projects__project_id__apps__app_id__agent_sessions__session_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SessionView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_agent_session_api_v1_projects__project_id__apps__app_id__agent_sessions__session_id__patch: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                session_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SessionChange"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SessionView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    close_agent_session_api_v1_projects__project_id__apps__app_id__agent_sessions__session_id__close_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                session_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SessionClose"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SessionView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_agent_session_events_api_v1_projects__project_id__apps__app_id__agent_sessions__session_id__events_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Events"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    record_agent_session_event_api_v1_projects__project_id__apps__app_id__agent_sessions__session_id__events_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                session_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EventRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EventView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_organization_agent_sessions_api_v1_agent_sessions_get: {
        parameters: {
            query?: {
                status?: string | null;
                q?: string | null;
                page?: number;
                per?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SessionPage"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_organization_agent_session_api_v1_agent_sessions_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SessionRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SessionView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_organization_agent_session_api_v1_agent_sessions__session_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SessionView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    close_organization_agent_session_api_v1_agent_sessions__session_id__close_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SessionClose"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SessionView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_organization_agent_session_events_api_v1_agent_sessions__session_id__events_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Events"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    record_organization_agent_session_event_api_v1_agent_sessions__session_id__events_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                session_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EventRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EventView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_agent_settings_api_v1_projects__project_id__agent_sessions_settings_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgentSettings"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    put_agent_settings_api_v1_projects__project_id__agent_sessions_settings_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AgentSettings"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AgentSettings"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    stream_events_api_v1_events_stream_get: {
        parameters: {
            query?: {
                after?: number | null;
                follow?: boolean;
            };
            header?: {
                "last-event-id"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/event-stream": unknown;
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    publish_live_events_api_v1_live_events_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Batch"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BatchResult"];
                };
            };
            413: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    live_status_api_v1_live_status_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LiveStatus"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_live_tasks_api_v1_live_tasks_get: {
        parameters: {
            query?: {
                project_id?: string | null;
                status?: ("running" | "done" | "failed" | "cancelled") | null;
                source?: ("manual" | "routine") | null;
                limit?: number;
                cursor?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TaskPage"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_live_task_api_v1_live_tasks__key__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TaskDetail"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_live_task_logs_api_v1_live_tasks__key__logs_get: {
        parameters: {
            query?: {
                after?: number;
                limit?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LogPage"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_live_routines_api_v1_live_routines_get: {
        parameters: {
            query?: {
                project_id?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Routines"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_live_routine_runs_api_v1_live_routines__key__runs_get: {
        parameters: {
            query?: {
                limit?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                key: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Runs"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_live_machines_api_v1_live_machines_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Machines"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    stream_live_api_v1_live_stream_get: {
        parameters: {
            query?: {
                project_id?: string[] | null;
                follow?: boolean;
            };
            header?: {
                "last-event-id"?: string | null;
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/event-stream": unknown;
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            429: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    get_live_settings_api_v1_projects__project_id__live_settings_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LiveSettings"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    put_live_settings_api_v1_projects__project_id__live_settings_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["LiveSettings"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["LiveSettings"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    github_organizations_api_v1_import_github_organizations_get: {
        parameters: {
            query: {
                host: string;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ImportOrganizations"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    github_organization_api_v1_import_github_organizations__login__get: {
        parameters: {
            query: {
                host: string;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                login: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ImportPreview"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    import_github_api_v1_import_github_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ImportRequest"];
            };
        };
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ImportQueued"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    organizations_api_v1_import__host_id__organizations_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                host_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ImportOrganizations"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    organization_api_v1_import__host_id__organizations__login__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                host_id: string;
                login: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ImportPreview"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    import_organization_api_v1_import_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ImportRequest"];
            };
        };
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ImportQueued"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_apps_api_apps_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppRow"][];
                };
            };
        };
    };
    add_app_api_apps_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AddAppRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppEntry"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    init_app_api_apps_init_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InitRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InitResult"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_detail_api_apps__id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppDetail"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    remove_app_api_apps__id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sync_app_api_apps__id__sync_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["app__schemas__projects__SyncRequest"] | null;
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppEntry"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_gitflow_api_apps__id__gitflow_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GitflowReport"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_gitflow_prompt_api_apps__id__gitflow_prompt_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BriefView"];
                    "text/markdown": unknown;
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_commits_api_apps__id__commits_get: {
        parameters: {
            query?: {
                limit?: number;
            };
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Commit"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_tags_api_apps__id__tags_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": string[];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_releases_api_apps__id__releases_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Release"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_branches_api_apps__id__branches_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Branch"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    start_branch_api_apps__id__branches_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StartBranchRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BranchResult"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_release_api_apps__id__release_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReleaseRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReleasePreview"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_next_version_api_apps__id__next_version_get: {
        parameters: {
            query?: {
                level?: string;
                branch?: string | null;
                component?: string | null;
            };
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NextVersion"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_deploy_api_apps__id__deploy_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DeployRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeployResult"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_diagnose_api_apps__id__diagnose_get: {
        parameters: {
            query?: {
                stage?: string | null;
            };
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Diagnosis"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    plan_branch_api_apps__id__branches_plan_get: {
        parameters: {
            query: {
                kind: string;
                code?: string;
                slug?: string | null;
            };
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BranchResult"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    checkout_api_apps__id__checkout_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CheckoutRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CheckedOut"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    propose_pull_request_api_apps__id__pull_request_get: {
        parameters: {
            query?: {
                base?: string | null;
                title?: string | null;
            };
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PullRequestProposal"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    open_pull_request_api_apps__id__pull_request_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PullRequestRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PullRequestResult"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    merge_pull_request_api_apps__id__merge_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MergeRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MergeResult"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_issue_api_apps__id__issues_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewIssueRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NewIssueResult"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    push_branch_api_apps__id__push_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PushBranchRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BranchPushed"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_manifest_api_apps__id__manifest_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppConfigBody"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    write_manifest_api_apps__id__manifest_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AppConfigBody"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppConfigBody"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    export_manifest_api_apps__id__manifest_export_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppConfigBody"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_cloud_api_apps__id__cloud_put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CloudRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_service_api_apps__id__services_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ServiceRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    changes_api_apps__id__changes_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Changes"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    install_platform_api_apps__id__install_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["InstallSpec"] | null;
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Installed"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    discard_api_apps__id__discard_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Changes"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    commit_api_apps__id__commit_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CommitRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommitResult"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    version_api_version_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Version"];
                };
            };
        };
    };
    matrix_api_matrix_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Matrix"];
                };
            };
        };
    };
    matrix_with_sources_api_matrix_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SourcesRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Matrix"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    gitflow_rules_api_gitflow_rules_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GitflowRules"];
                };
            };
        };
    };
    template_prompt_api_templates_prompt_get: {
        parameters: {
            query: {
                type: string;
                template: string;
                stack?: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BriefView"];
                    "text/markdown": unknown;
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    job_api_v1_jobs__id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JobOut"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    job_logs_api_v1_jobs__id__logs_get: {
        parameters: {
            query?: {
                after?: number;
                limit?: number;
            };
            header?: never;
            path: {
                id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JobLogsOut"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    jobs_api_v1_jobs_get: {
        parameters: {
            query: {
                app: string;
                kinds?: string | null;
                page?: number;
                per?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["JobPage"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    protection_status_api_v1_projects__project_id__apps__app_id__protection_get: {
        parameters: {
            query?: {
                refresh?: boolean;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Protection"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_protection_api_v1_projects__project_id__apps__app_id__protection_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProtectionRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Protection"];
                };
            };
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalHeld"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    apply_protection_api_v1_projects__project_id__apps__app_id__protection_apply_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Protection"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    protection_default_api_v1_settings_protection_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProtectionDefault"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_protection_default_api_v1_settings_protection_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ProtectionDefault"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProtectionDefault"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_freezes_api_v1_freezes_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Freezes"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_freeze_api_v1_freezes_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FreezeRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FreezeView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_freeze_api_v1_freezes__freeze_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                freeze_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_freeze_api_v1_freezes__freeze_id__patch: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                freeze_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FreezeChange"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FreezeView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    calendar_api_v1_calendar_get: {
        parameters: {
            query?: {
                month?: string | null;
                app?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Calendar"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    approval_policies_api_v1_approval_policies_get: {
        parameters: {
            query?: {
                project?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalPolicies"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    save_approval_policies_api_v1_approval_policies_put: {
        parameters: {
            query?: {
                project?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ApprovalPoliciesChange"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalPolicies"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    drop_approval_policies_api_v1_approval_policies_delete: {
        parameters: {
            query: {
                project: string;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    preview_approval_policies_api_v1_approval_policies_preview_get: {
        parameters: {
            query?: {
                project?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalPreview"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_approvals_api_v1_approvals_get: {
        parameters: {
            query?: {
                status?: ("pending" | "history" | "approved" | "rejected" | "expired" | "cancelled") | null;
                project?: string | null;
                kind?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalList"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    approval_counts_api_v1_approvals_counts_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalCounts"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_approval_api_v1_approvals__request_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                request_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalRequestView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    approve_api_v1_approvals__request_id__approve_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                request_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["ApprovalDecisionRequest"] | null;
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalRequestView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    reject_api_v1_approvals__request_id__reject_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                request_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["ApprovalDecisionRequest"] | null;
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalRequestView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    search_items_api_v1_hub_items_get: {
        parameters: {
            query?: {
                kind?: components["schemas"]["Kind"] | null;
                q?: string | null;
                scope?: components["schemas"]["Visibility"] | null;
                target?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Items"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_item_api_v1_hub_items_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ItemRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ItemView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_item_api_v1_hub_items__item_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                item_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ItemDetail"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    publish_version_api_v1_hub_items__item_id__versions_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                item_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["VersionUpload"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Published"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    download_version_api_v1_hub_items__item_id__versions__version__download_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                item_id: string;
                version: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/zip": unknown;
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    yank_version_api_v1_hub_items__item_id__versions__version__yank_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                item_id: string;
                version: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VersionView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    preview_install_api_v1_hub_items__item_id__install_preview_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                item_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InstallRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InstallPlan"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    install_item_api_v1_hub_items__item_id__install_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                item_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["InstallRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InstallPlan"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_services_api_v1_projects__project_id__apps__app_id__services_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppServices"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    add_service_api_apps__id__services_post_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ServiceRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    enable_service_api_v1_projects__project_id__apps__app_id__services__kind__put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                kind: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ServiceEnable"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppServiceView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    disable_service_api_v1_projects__project_id__apps__app_id__services__kind__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                kind: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_runtime_tokens_api_v1_projects__project_id__apps__app_id__services_secrets_runtime_tokens_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RuntimeTokens"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    issue_runtime_token_api_v1_projects__project_id__apps__app_id__services_secrets_runtime_tokens_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RuntimeTokenRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RuntimeTokenIssued"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    revoke_runtime_token_api_v1_projects__project_id__apps__app_id__services_secrets_runtime_tokens__token_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                token_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_secrets_api_v1_projects__project_id__apps__app_id__services_secrets_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Secrets"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_secret_api_v1_projects__project_id__apps__app_id__services_secrets_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SecretRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SecretView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    secrets_access_log_api_v1_projects__project_id__apps__app_id__services_secrets_access_log_get: {
        parameters: {
            query?: {
                limit?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AccessLog"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_secret_api_v1_projects__project_id__apps__app_id__services_secrets__secret_id__get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                secret_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SecretView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    overwrite_secret_api_v1_projects__project_id__apps__app_id__services_secrets__secret_id__put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                secret_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SecretWrite"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SecretView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_secret_api_v1_projects__project_id__apps__app_id__services_secrets__secret_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                secret_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SecretView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    retry_secret_scope_api_v1_projects__project_id__apps__app_id__services_secrets__secret_id__scopes__scope__retry_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                secret_id: string;
                scope: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SecretRetry"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SecretView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_runtime_secrets_api_v1_runtime_secrets_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RuntimeSecrets"];
                };
            };
        };
    };
    read_runtime_secret_api_v1_runtime_secrets__name__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                name: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RuntimeSecrets"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_connections_api_v1_services_secrets_connections_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Connections"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_connection_api_v1_services_secrets_connections_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ConnectionRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConnectionView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    connect_template_api_v1_services_secrets_backends__plugin__connect_yaml_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                plugin: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/plain": string;
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_connection_api_v1_services_secrets_connections__connection_id__delete: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                connection_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_connection_api_v1_services_secrets_connections__connection_id__patch: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                connection_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ConnectionChange"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConnectionView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    make_default_connection_api_v1_services_secrets_connections__connection_id__default_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                connection_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConnectionView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    test_connection_api_v1_services_secrets_connections__connection_id__test_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                connection_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConnectionTest"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_secret_policy_api_v1_services_secrets_policy_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SecretPolicyView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_secret_policy_api_v1_services_secrets_policy_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SecretPolicyRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SecretPolicyView"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    project_security_api_v1_projects__project_id__security_get: {
        parameters: {
            query?: {
                filter?: "all" | "prod" | "fixable" | "fixed";
                page?: number;
                per_page?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProjectSecurity"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    project_security_apps_api_v1_projects__project_id__security_apps_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppSecurityList"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    project_security_trend_api_v1_projects__project_id__security_trend_get: {
        parameters: {
            query?: {
                weeks?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SecurityTrend"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    project_security_prompt_api_v1_projects__project_id__security_prompt_get: {
        parameters: {
            query?: {
                filter?: "all" | "prod" | "fixable" | "fixed";
                vuln?: string | null;
                app?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FixPromptView"];
                    "text/markdown": unknown;
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    project_security_scan_api_v1_projects__project_id__security_scan_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SecurityScanState"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    scan_project_security_api_v1_projects__project_id__security_scan_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SecurityScanQueued"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    open_security_fix_pr_api_v1_projects__project_id__security_fix_pr_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["SecurityFixRequest"];
            };
        };
        responses: {
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SecurityFixQueued"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    accept_risk_api_v1_projects__project_id__security_risks_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AcceptRiskRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AcceptedRisk"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    revoke_risk_api_v1_projects__project_id__security_risks__vuln_id__delete: {
        parameters: {
            query?: {
                app_id?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                vuln_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    plugins_api_v1_plugins_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Plugins"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    plugin_options_api_v1_plugins__slug__options_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PluginOptions"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_plugin_options_api_v1_plugins__slug__options_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                slug: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PluginOptions"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PluginOptions"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    last_checks_api_v1_connections_deploy_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConnectionResult"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    last_check_api_v1_connections_deploy__plugin__check_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                plugin: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConnectionResult"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    check_api_v1_connections_deploy__plugin__check_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                plugin: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConnectionResult"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    fix_prompt_api_v1_connections_deploy__plugin__prompt_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                plugin: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ConnectionFixPromptView"];
                    "text/markdown": unknown;
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    openid_configuration__well_known_openid_configuration_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    jwks__well_known_jwks_json_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
        };
    };
    identity_token_api_v1_identity_token_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["IdentityTokenRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["IdentityToken"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    dashboard_api_v1_dashboard_get: {
        parameters: {
            query?: {
                fresh?: boolean;
                tz?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Dashboard"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    dashboard_in_progress_api_v1_dashboard_in_progress_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ActiveDeployment"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    insights_api_v1_insights_get: {
        parameters: {
            query?: {
                scope?: string;
                id?: string | null;
                period?: number;
                section?: string;
                page?: number;
                per_page?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Insights"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_activity_api_v1_projects__project_id__apps__app_id__activity_get: {
        parameters: {
            query?: {
                kind?: string | null;
                limit?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppActivity"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    timeline_api_v1_projects__project_id__apps__app_id__releases__tag__timeline_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                project_id: string;
                app_id: string;
                tag: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Timeline"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    audit_api_v1_access_audit_get: {
        parameters: {
            query?: {
                service?: string | null;
                page?: number | null;
                per?: number;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Audit"] | components["schemas"]["AuditPage"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    grants_api_v1_access_grants_get: {
        parameters: {
            query?: {
                person?: string | null;
                service?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Who"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    run_sync_api_v1_access_syncs_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["app__schemas__service_access__SyncRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Plan"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    grant_person_api_v1_access_people__person__grants_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                person: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PersonGrant"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Plan"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    revoke_person_api_v1_access_people__person__grants__service___resource__delete: {
        parameters: {
            query?: {
                apply?: boolean;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                person: string;
                service: string;
                resource: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Plan"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    offboard_person_api_v1_access_people__person__delete: {
        parameters: {
            query?: {
                apply?: boolean;
                remove_from_platform?: boolean;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path: {
                person: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Plan"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    branch_protection_api_v1_access_branch_protection_get: {
        parameters: {
            query?: {
                repo?: string | null;
                host?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BranchProtection"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    repo_settings_api_v1_access_repo_settings_get: {
        parameters: {
            query?: {
                repo?: string | null;
                host?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrgSettings"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_repo_settings_api_v1_access_repo_settings_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RepoSettingsRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepoSettingsPlan"];
                };
            };
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ApprovalHeld"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    repo_settings_default_api_v1_access_repo_settings_default_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepoSettingsChange"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_repo_settings_default_api_v1_access_repo_settings_default_put: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RepoSettingsChange"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["RepoSettingsChange"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    github_branch_protection_api_v1_access_github_branch_protection_get: {
        parameters: {
            query?: {
                repo?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BranchProtection"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    github_repo_settings_api_v1_access_github_repo_settings_get: {
        parameters: {
            query?: {
                repo?: string | null;
            };
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["OrgSettings"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    health_api_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Health"];
                };
            };
        };
    };
    instance_health_api_v1_instance_health_get: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["InstanceHealthOut"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    send_test_email_api_v1_instance_test_email_post: {
        parameters: {
            query?: never;
            header?: {
                "X-Organization"?: string | null;
            };
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["TestEmailOut"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    send_feedback_api_v1_feedback_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["FeedbackRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["FeedbackResult"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    sync_app_api_apps__id__sync_post_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["app__schemas__projects__SyncRequest"] | null;
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppEntry"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_gitflow_api_apps__id__gitflow_get_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["GitflowReport"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_gitflow_prompt_api_apps__id__gitflow_prompt_get_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BriefView"];
                    "text/markdown": unknown;
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_commits_api_apps__id__commits_get_in_project: {
        parameters: {
            query?: {
                limit?: number;
            };
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Commit"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_tags_api_apps__id__tags_get_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": string[];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_releases_api_apps__id__releases_get_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Release"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_branches_api_apps__id__branches_get_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Branch"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    start_branch_api_apps__id__branches_post_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StartBranchRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BranchResult"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_release_api_apps__id__release_post_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ReleaseRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReleasePreview"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_next_version_api_apps__id__next_version_get_in_project: {
        parameters: {
            query?: {
                level?: string;
                branch?: string | null;
                component?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NextVersion"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_deploy_api_apps__id__deploy_post_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["DeployRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["DeployResult"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    app_diagnose_api_apps__id__diagnose_get_in_project: {
        parameters: {
            query?: {
                stage?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Diagnosis"][];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    plan_branch_api_apps__id__branches_plan_get_in_project: {
        parameters: {
            query: {
                kind: string;
                code?: string;
                slug?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BranchResult"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    checkout_api_apps__id__checkout_post_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CheckoutRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CheckedOut"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    propose_pull_request_api_apps__id__pull_request_get_in_project: {
        parameters: {
            query?: {
                base?: string | null;
                title?: string | null;
            };
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PullRequestProposal"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    open_pull_request_api_apps__id__pull_request_post_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PullRequestRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PullRequestResult"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    merge_pull_request_api_apps__id__merge_post_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MergeRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["MergeResult"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_issue_api_apps__id__issues_post_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["NewIssueRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["NewIssueResult"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    push_branch_api_apps__id__push_post_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PushBranchRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["BranchPushed"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    read_manifest_api_apps__id__manifest_get_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppConfigBody"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    write_manifest_api_apps__id__manifest_put_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AppConfigBody"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppConfigBody"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    export_manifest_api_apps__id__manifest_export_post_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AppConfigBody"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_cloud_api_apps__id__cloud_put_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CloudRequest"];
            };
        };
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        [key: string]: unknown;
                    };
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    changes_api_apps__id__changes_get_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Changes"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    install_platform_api_apps__id__install_post_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["InstallSpec"] | null;
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Installed"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    discard_api_apps__id__discard_post_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Changes"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    commit_api_apps__id__commit_post_in_project: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                project_id: string;
                app_id: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CommitRequest"];
            };
        };
        responses: {
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CommitResult"];
                };
            };
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
}
