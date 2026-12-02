"""User-controlled session uploads; no shared cache or disk writes for CSV/model uploads."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'src/models'))


def create_demo_service(history_bytes, model_archive_bytes=None):
    from src.deployment.dataset import validate_history_bytes
    from src.deployment.model_bundle import read_model_archive
    from forecast_service import ForecastService
    validate_history_bytes(history_bytes, ROOT)
    models = read_model_archive(model_archive_bytes, ROOT) if model_archive_bytes is not None else None
    return ForecastService(history_bytes=history_bytes, model_bytes=models, history_source='session_upload')


def clear_demo_session():
    import streamlit as st
    for key in list(st.session_state):
        if key.startswith('_demo_') or key in {'demo_csv', 'demo_model_zip', 'demo_authorized'}:
            del st.session_state[key]


def upload_service():
    import streamlit as st
    st.info('Upload-based university demonstration — not an automatic public forecasting deployment. '
            'Files are processed by this server for your session; upload only files you are authorized to process.')
    ready = '_demo_service' in st.session_state
    with st.expander('Session demonstration inputs', expanded=not ready):
        with st.form('demo_inputs'):
            csv = st.file_uploader('Frozen historical CSV', type=['csv'], key='demo_csv')
            bundle = st.file_uploader('Trusted model-only ZIP (required if models are not installed)',
                                      type=['zip'], key='demo_model_zip')
            consent = st.checkbox('I am authorized to upload and process these files for this session demonstration.',
                                  key='demo_authorized')
            submitted = st.form_submit_button('Open demonstration')
        if submitted:
            if not consent or csv is None:
                st.warning('Select the original frozen CSV and confirm your authority to process these files.')
            else:
                try:
                    # Bytes are validated before parsing/deserializing. Nothing is
                    # written to root data/models or any shared Streamlit cache.
                    service = create_demo_service(csv.getvalue(), bundle.getvalue() if bundle is not None else None)
                    st.session_state['_demo_service'] = service
                    st.session_state['_demo_forecasts'] = {}
                    st.rerun()
                except (ValueError, OSError) as error:
                    st.error(str(error))
        if ready:
            st.button('Clear demonstration session', on_click=clear_demo_session)
        st.caption('Use data/processed/vegetables_2017_2026.csv and artifacts/model_only_bundle.zip from '
                   'the local project. Only the known frozen release is accepted. No files are published by this mode.')
    if '_demo_service' not in st.session_state:
        st.stop()
    return st.session_state['_demo_service']
