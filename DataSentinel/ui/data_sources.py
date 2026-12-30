import html
import streamlit as st
import logging
from modules.source_service import SourceService, CONNECTORS
logger=logging.getLogger(__name__)


def _workspace_flow(service):
    with st.form('ds5_source_form'):
        name=st.text_input('Source name',max_chars=120)
        if st.form_submit_button('Create Data Source',type='primary'):
            try: service.create_source(name); st.session_state['flash_ds']='Data source created.'; st.rerun()
            except Exception as e: logger.exception('Source creation failed'); st.error(f'Could not create source: {e}')
    active={r['source_id']:r['source_name'] for r in service.sources() if r['status']=='Active'}
    st.subheader('Register Dataset')
    if active:
        sid=st.selectbox('Source',list(active),format_func=active.get)
        pairs=service.allowed_schemas()
        if pairs:
            cat=st.selectbox('Catalog',sorted({p[0] for p in pairs}))
            schema=st.selectbox('Schema',[p[1] for p in pairs if p[0]==cat])
            try:
                tables=service.tables(cat,schema)
                if tables:
                    table=st.selectbox('Table',tables)
                    if st.button('Preview schema'): st.dataframe(service.describe(cat,schema,table),hide_index=True)
                    if st.button('Register Dataset',type='primary'): service.register_dataset(sid,cat,schema,table); st.session_state['flash_ds']='Dataset registered.'; st.rerun()
                else: st.info('No accessible tables in this schema.')
            except Exception: logger.exception('Dataset discovery or registration failed'); st.error('Table discovery or registration failed. Check app permissions and logs.')
        else: st.info('No approved schemas configured.')
    else: st.info('Create a data source first.')


def _upload_flow(service):
    with st.form('ds_upload_form',clear_on_submit=False):
        name=st.text_input('Data source name',max_chars=120,placeholder='e.g. Q4 sales export')
        tname=st.text_input('Table name for uploaded data',max_chars=63,help='Created in workspace.uploads. Lowercase letters, digits, underscores only.')
        f=st.file_uploader('Upload file',type=['csv','xlsx','xls','json','parquet'],help='CSV, Excel, JSON or Parquet. First 50,000 rows are loaded.')
        if st.form_submit_button('Upload & Register',type='primary'):
            try:
                if not name: raise ValueError('Enter a data source name.')
                if not tname: raise ValueError('Enter a table name.')
                if not f: raise ValueError('Choose a file to upload.')
                sid=service.create_source(name,source_type='File Upload')
                cat,sch,tbl=service.upload_dataset(f,tname)
                service.register_dataset(sid,cat,sch,tbl)
                st.session_state['flash_ds']=f'Uploaded {f.name} and registered dataset {cat}.{sch}.{tbl}.'
                st.rerun()
            except Exception as e:
                logger.exception('File upload failed'); st.error(f'Upload failed: {e}')
    st.caption('Uploaded files become Delta tables in workspace.uploads, fully queryable by the monitoring engine.')


def _connector_flow(service):
    with st.form('ds_connector_form'):
        name=st.text_input('Connection name',max_chars=120,placeholder='e.g. Sales PostgreSQL')
        ctype=st.selectbox('Source type',CONNECTORS)
        c1,c2=st.columns(2)
        host=c1.text_input('Host / endpoint',placeholder='db.example.com')
        port=c2.text_input('Port',placeholder='5432')
        c3,c4=st.columns(2)
        database=c3.text_input('Database / bucket',placeholder='sales_db')
        extra=c4.text_input('Additional details (optional)',placeholder='warehouse, region, …')
        if st.form_submit_button('Save Connection Request',type='primary'):
            try:
                service.create_connector(name,ctype,{'host':host,'port':port,'database':database,'details':extra})
                st.session_state['flash_ds']=f'{ctype} connection request saved as Pending. An administrator completes the ingestion setup.'
                st.rerun()
            except Exception as e:
                logger.exception('Connector request failed'); st.error(f'Could not save connection: {e}')
    st.info('Credentials are not stored in this release. Pending connections are ingested and activated by an administrator.')


def show_data_sources():
    st.title('Data Sources')
    service=SourceService()
    flash=st.session_state.pop('flash_ds',None)
    if flash: st.success(flash)
    sources=service.sources(); datasets=service.datasets()
    a,b,c=st.columns(3)
    a.metric('Active Sources',sum(r['status']=='Active' for r in sources))
    b.metric('Pending Connections',sum(r['status']=='Pending' for r in sources))
    c.metric('Registered Datasets',sum(r['status']=='Active' for r in datasets))
    mode=st.radio('Choose how you want to add data',['Databricks workspace table','File upload','External connector'],horizontal=True)
    if mode=='Databricks workspace table': _workspace_flow(service)
    elif mode=='File upload': _upload_flow(service)
    else: _connector_flow(service)
    st.subheader('Registered Sources')
    if sources: st.dataframe([{k:r[k] for k in ('source_name','source_type','status')} for r in sources],hide_index=True)
    pending=[r for r in sources if r['status']=='Pending']
    if pending:
        st.subheader('Pending connector requests')
        st.caption('These external connectors are NOT configured: no credentials are stored and no data is ingested. An administrator must complete ingestion setup before they become Active.')
        for r in pending:
            st.markdown('<span class="sev-badge sev-medium">Pending</span> <b>'+html.escape(r['source_name'])+'</b> — '+html.escape(r.get('source_type') or 'External connector')+' · awaiting administrator setup',unsafe_allow_html=True)
    st.subheader('Registered Datasets')
    if datasets: st.dataframe([{k:r[k] for k in ('catalog_name','schema_name','table_name','status')} for r in datasets],hide_index=True)
    with st.expander('Deactivate a source or dataset'):
        kind=st.radio('Record type',['data_sources','datasets'],horizontal=True)
        records=[r for r in (sources if kind=='data_sources' else datasets) if r['status'] in ('Active','Pending')]
        if records:
            pk='source_id' if kind=='data_sources' else 'dataset_id'
            names={r[pk]:r.get('source_name') or '.'.join(r[k] for k in ('catalog_name','schema_name','table_name')) for r in records}
            rid=st.selectbox('Record',list(names),format_func=names.get)
            if st.checkbox('Confirm deactivation') and st.button('Deactivate'):
                service.deactivate(kind,rid); st.rerun()
        st.caption('History is retained. Deactivated sources are excluded from active monitoring.')
