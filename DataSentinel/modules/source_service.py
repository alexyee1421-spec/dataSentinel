"""Databricks source registration. Shared app credentials: explicit schema allowlist."""
import os, json, re
from auth.user_service import register_current_user
from auth.auth_service import require_write

CONNECTORS=['Snowflake','PostgreSQL','MySQL','SQL Server','Oracle','Amazon S3','Azure Blob Storage','Google Cloud Storage','BigQuery','REST API']
UPLOAD_SCHEMA=('workspace','uploads')
MAX_UPLOAD_ROWS=50000


def ident(value):
    if not isinstance(value, str) or not value or '\x00' in value:
        raise ValueError('Invalid identifier')
    return '`' + value.replace('`', '``') + '`'


class SourceService:
    def __init__(self):
        self.repo = register_current_user()
        self.repo._active()
        self.db = self.repo.db

    def allowed_schemas(self):
        # Administrator must explicitly approve shared data. Never expose metadata schema.
        raw = os.getenv('DATASENTINEL_ALLOWED_SCHEMAS', 'samples.nyctaxi,samples.tpch,workspace.uploads')
        pairs = [tuple(x.strip().split('.')) for x in raw.split(',') if x.strip()]
        return sorted({p for p in pairs if len(p)==2 and all(p) and tuple(x.lower() for x in p) != ('workspace','datasentinel')})

    def tables(self, catalog, schema):
        if (catalog, schema) not in self.allowed_schemas():
            raise PermissionError('Schema not approved')
        return [r['tableName'] for r in self.db.query(f'SHOW TABLES IN {ident(catalog)}.{ident(schema)}') if not r.get('isTemporary')]

    def describe(self, catalog, schema, table):
        if table not in self.tables(catalog, schema):
            raise PermissionError('Table not accessible')
        path = '.'.join(map(ident, (catalog,schema,table)))
        self.db.query(f'SELECT * FROM {path} LIMIT 0')
        rows = self.db.query(f'DESCRIBE TABLE {path}')
        result = []
        for row in rows:
            if not row['col_name'] or row['col_name'].startswith('#'): break
            result.append({'Column':row['col_name'], 'Type':row['data_type']})
        return result

    def sources(self):
        return self.repo.list('data_sources', 1000)

    def datasets(self):
        return self.repo.list('datasets', 1000)

    def create_source(self, name, source_type='Databricks', status='Active', config=None):
        require_write()
        name = name.strip()
        if not name or len(name)>120: raise ValueError('Enter a source name of 1–120 characters')
        if any(r['source_name'].casefold()==name.casefold() and r['status']=='Active' for r in self.sources()):
            raise ValueError('Source name already exists')
        return self.repo.create('data_sources', {'source_name':name,'source_type':source_type,'connection_config':json.dumps(config or {'mode':'app_service_principal'}),'status':status})

    def create_connector(self, name, connector_type, config):
        if connector_type not in CONNECTORS: raise ValueError('Unsupported connector type')
        config = {k:str(v).strip() for k,v in (config or {}).items() if str(v or '').strip()}
        return self.create_source(name, source_type=connector_type, status='Pending', config=config)

    @staticmethod
    def _sanitize_columns(columns):
        seen={}; out=[]
        for col in columns:
            col=''.join(ch if (ch.isalnum() or ch=='_') else '_' for ch in str(col).strip().lower().replace(' ','_')).strip('_') or 'col'
            if col[0].isdigit(): col='c_'+col
            while col in seen:
                seen[col]+=1; col=f'{col}_{seen[col]}'
            seen[col]=0; out.append(col)
        return out

    @staticmethod
    def _sql_type(dtype):
        import pandas as pd
        if pd.api.types.is_bool_dtype(dtype): return 'BOOLEAN'
        if pd.api.types.is_integer_dtype(dtype): return 'BIGINT'
        if pd.api.types.is_float_dtype(dtype): return 'DOUBLE'
        if pd.api.types.is_datetime64_any_dtype(dtype): return 'TIMESTAMP'
        return 'STRING'

    @staticmethod
    def _norm_value(v):
        import pandas as pd
        if v is None or pd.isna(v): return None
        if hasattr(v,'to_pydatetime'): return v.to_pydatetime()
        if hasattr(v,'item'):
            try: return v.item()
            except Exception: return v
        return v

    def upload_dataset(self, file, table_name):
        require_write()
        import pandas as pd
        name=(table_name or '').strip().lower()
        if not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', name):
            raise ValueError('Table name must start with a letter and use only lowercase letters, digits and underscores (max 63)')
        fn=(file.name or '').lower()
        if fn.endswith('.csv'): df=pd.read_csv(file)
        elif fn.endswith(('.xlsx','.xls')): df=pd.read_excel(file)
        elif fn.endswith('.json'): df=pd.read_json(file)
        elif fn.endswith('.parquet'): df=pd.read_parquet(file)
        else: raise ValueError('Unsupported file type — use CSV, Excel, JSON or Parquet')
        df.columns=self._sanitize_columns(df.columns)
        if df.empty: raise ValueError('The uploaded file has no data rows')
        if len(df)>MAX_UPLOAD_ROWS: df=df.head(MAX_UPLOAD_ROWS)
        col_types={c:self._sql_type(df[c].dtype) for c in df.columns}
        raw=df.astype(object).where(pd.notna(df), None)
        rows=[[self._norm_value(v) for v in r] for r in raw.itertuples(index=False, name=None)]
        cols=list(df.columns)
        defs=', '.join(f'{ident(c)} {col_types[c]}' for c in cols)
        path=f'{ident(UPLOAD_SCHEMA[0])}.{ident(UPLOAD_SCHEMA[1])}.{ident(name)}'
        self.db.execute(f'CREATE OR REPLACE TABLE {path} ({defs})')
        ph=', '.join(['?']*len(cols))
        for i in range(0, len(rows), 500):
            part=rows[i:i+500]
            values=', '.join(f'({ph})' for _ in part)
            params=[v for r in part for v in r]
            self.db.execute(f'INSERT INTO {path} VALUES {values}', params)
        return UPLOAD_SCHEMA[0], UPLOAD_SCHEMA[1], name

    def register_dataset(self, source_id, catalog, schema, table):
        require_write()
        source = self.repo.get('data_sources',source_id)
        if not source or source['status']!='Active': raise PermissionError('Active owned source required')
        self.describe(catalog,schema,table)
        for r in self.datasets():
            if (r['source_id'],r['catalog_name'],r['schema_name'],r['table_name'])==(source_id,catalog,schema,table):
                if r['status']!='Active': self.repo.update('datasets',r['dataset_id'],{'status':'Active'})
                return r['dataset_id']
        return self.repo.create('datasets',{'catalog_name':catalog,'schema_name':schema,'table_name':table,'status':'Active'},parent_id=source_id)

    def deactivate(self, kind, record_id):
        require_write()
        if kind not in ('data_sources','datasets'): raise ValueError('Unsupported entity')
        return self.repo.delete(kind,record_id)
