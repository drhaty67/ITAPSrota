"""
Supabase client singletons.

- get_supabase()       — anon/public client, used for all user-facing operations.
                         RLS enforces data access.
- get_admin_client()   — service-role client, ONLY for super-admin server-side
                         operations (user creation, role assignment).
                         Never expose to the browser or use in page logic.
"""
import os
import streamlit as st
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()


@st.cache_resource
def get_supabase() -> Client:
    url = os.environ.get("SUPABASE_URL", "")
    key = os.environ.get("SUPABASE_ANON_KEY", "")
    if not url or not key:
        raise EnvironmentError(
            "SUPABASE_URL and SUPABASE_ANON_KEY must be set in your .env file."
        )
    return create_client(url, key)


@st.cache_resource
def get_admin_client() -> Client:
    """
    Service-role client.  Bypasses RLS — use ONLY in super-admin service layer.
    """
    url = os.environ.get("SUPABASE_URL", "")
    service_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not url or not service_key:
        raise EnvironmentError(
            "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in your .env file."
        )
    return create_client(url, service_key)
