import { fontes } from '../i18n/pt-BR/fontes';

export interface SetupStep {
  label: string;
  url?: string;
  urlLabel?: string;
}

export interface ConnectorMeta {
  connector_id: string;
  display_name: string;
  auth_type: 'oauth' | 'local' | 'bridge' | 'filesystem' | 'token';
  category: 'communication' | 'documents' | 'pim' | 'other';
  icon: string;
  color: string;
  description: string;
  unitLabel?: string;  // "emails", "messages", "meeting notes", "pages", "notes", etc.
  steps?: SetupStep[];
  troubleshooting?: string[];
  inputFields?: Array<{
    name: string;
    placeholder: string;
    type?: 'text' | 'password' | 'number' | 'select';
    required?: boolean;
    defaultValue?: string;
    options?: Array<{ value: string; label: string }>;
  }>;
}

export interface OAuthSetupInfo {
  provider: string;
  setup_url: string;
  setup_hint: string;
  has_credentials: boolean;
}

export interface ConnectorInfo {
  connector_id: string;
  display_name: string;
  auth_type: "oauth" | "local" | "bridge" | "filesystem" | "token";
  connected: boolean;
  auth_url?: string;
  mcp_tools?: string[];
  chunks?: number;
  oauth_setup?: OAuthSetupInfo | null;
}

export interface SyncStatus {
  state: "idle" | "syncing" | "stopping" | "paused" | "error";
  items_synced: number;
  items_total: number;
  /** Items processed in the current (or most recent) run only. `null`
   *  when no sync has been triggered through this server session yet. */
  new_items_synced?: number | null;
  /** ISO 8601 timestamp of the oldest indexed item, used to label how far
   *  back the corpus reaches ("past 3 months", "past 5 years"). `null`
   *  before anything is indexed. */
  oldest_item_date?: string | null;
  last_sync: string | null;
  error: string | null;
}

export interface ConnectRequest {
  path?: string;
  token?: string;
  code?: string;
  email?: string;
  password?: string;
  /** Non-secret connector configuration such as a weather location or RSS feeds. */
  config?: Record<string, unknown>;
  host?: string;
  port?: number;
  security?: 'tls' | 'starttls';
}

/** Response from POST /v1/connectors/{id}/connect.
 *  For OAuth connectors, pasting a Client ID / Secret pair only registers the
 *  app credentials; the backend returns `status: "oauth_required"` plus an
 *  `oauth_start` path the UI must open to run the browser consent flow that
 *  actually mints an access token (see issue #512). */
export interface ConnectResponse {
  connector_id: string;
  connected: boolean;
  status: "connected" | "pending" | "oauth_required" | "disconnected";
  oauth_start?: string;
  sync_status?: string | null;
}

export type WizardStep = "pick" | "connect" | "ingest" | "ready";

// Backward-compatible alias
export type SourceCard = ConnectorMeta;

export type ConnectorCategory = ConnectorMeta['category'];

const c = fontes.catalogo;

/** Conectores que dependem de apps do macOS (ver decisão F1-T05 no plano). */
const CONECTORES_SOMENTE_MACOS = new Set(['imessage', 'apple_notes', 'apple_contacts']);

export function ehSomenteMacos(connectorId: string): boolean {
  return CONECTORES_SOMENTE_MACOS.has(connectorId);
}

export const SOURCE_CATALOG: ConnectorMeta[] = [
  // ── Upload / Paste ─────────────────────────────────────────────────
  {
    connector_id: 'upload',
    display_name: c.enviarOuColar.nome,
    auth_type: 'filesystem',
    category: 'other',
    icon: 'FileUp',
    color: 'text-blue-400',
    description: c.enviarOuColar.descricao,
    unitLabel: c.enviarOuColar.unidade,
    steps: [
      { label: fontes.enviarOuColarDescricao },
    ],
    inputFields: [],
  },
  // ── Communication ──────────────────────────────────────────────────
  {
    // Unified Gmail card. Defaults to the IMAP (app-password) flow because
    // it needs no Google Cloud setup; the OAuth path is offered as an
    // "Advanced" disclosure rendered in DataSourcesPage.
    connector_id: 'gmail_imap',
    display_name: 'Gmail',
    auth_type: 'oauth',
    category: 'communication',
    icon: 'Mail',
    color: 'text-red-400',
    description: c.gmail.descricao,
    unitLabel: c.gmail.unidade,
    steps: [
      {
        label: c.gmail.passo1,
        url: 'https://myaccount.google.com/apppasswords',
        urlLabel: c.gmail.linkPasso1,
      },
    ],
    troubleshooting: [
      c.gmail.dica1,
      c.gmail.dica2,
    ],
    inputFields: [
      { name: 'email', placeholder: 'you@gmail.com', type: 'text' },
      { name: 'password', placeholder: c.gmail.senhaDeApp, type: 'password' },
    ],
  },
  {
    connector_id: 'imap',
    display_name: c.imap.nome,
    auth_type: 'oauth',
    category: 'communication',
    icon: 'Mail',
    color: 'text-amber-400',
    description: c.imap.descricao,
    unitLabel: c.imap.unidade,
    steps: [
      {
        label: c.imap.passo1,
      },
    ],
    troubleshooting: [
      c.imap.dica1,
      c.imap.dica2,
      c.imap.dica3,
    ],
    inputFields: [
      { name: 'email', placeholder: 'you@example.com', type: 'text' },
      { name: 'password', placeholder: c.imap.senhaDeApp, type: 'password' },
      {
        name: 'host',
        placeholder: c.imap.servidorOpcional,
        type: 'text',
        required: false,
      },
      {
        name: 'port',
        placeholder: c.imap.portaOpcional,
        type: 'number',
        required: false,
      },
      {
        name: 'security',
        placeholder: c.imap.segurancaConexao,
        type: 'select',
        defaultValue: 'tls',
        options: [
          { value: 'tls', label: c.imap.tls },
          { value: 'starttls', label: c.imap.starttls },
        ],
      },
    ],
  },
  {
    connector_id: 'slack',
    display_name: 'Slack',
    auth_type: 'oauth',
    category: 'communication',
    icon: 'Hash',
    color: 'text-purple-400',
    description: c.slack.descricao,
    unitLabel: c.slack.unidade,
    steps: [
      {
        label: c.slack.passo1,
        url: 'https://api.slack.com/apps',
        urlLabel: c.slack.linkPasso1,
      },
      {
        label: c.slack.passo2,
      },
      {
        label: 'channels:history • channels:read • groups:history • groups:read • im:history • im:read • mpim:history • mpim:read • users:read',
      },
      {
        label: c.slack.passo4,
      },
      {
        label: c.slack.passo5,
      },
      {
        label: c.slack.passo6,
        url: 'https://github.com/open-jarvis/OpenJarvis/blob/main/assets/openjarvis-slack-icon.jpg',
        urlLabel: c.slack.linkPasso6,
      },
    ],
    inputFields: [
      { name: 'token', placeholder: 'xoxp-...', type: 'password' },
    ],
  },
  {
    connector_id: 'notion',
    display_name: 'Notion',
    auth_type: 'oauth',
    category: 'documents',
    icon: 'FileText',
    color: 'text-gray-300',
    description: c.notion.descricao,
    unitLabel: c.notion.unidade,
    steps: [
      {
        label: c.notion.passo1,
        url: 'https://www.notion.so/profile/integrations',
        urlLabel: c.notion.linkPasso1,
      },
      {
        label: c.notion.passo2,
      },
      {
        label: c.notion.passo3,
      },
      {
        label: c.notion.passo4,
      },
    ],
    inputFields: [
      { name: 'token', placeholder: 'ntn_...', type: 'password' },
    ],
  },
  {
    connector_id: 'granola',
    display_name: 'Granola',
    auth_type: 'oauth',
    category: 'documents',
    icon: 'Mic',
    color: 'text-amber-400',
    description: c.granola.descricao,
    unitLabel: c.granola.unidade,
    steps: [
      { label: c.granola.passo1 },
      { label: c.granola.passo2 },
    ],
    inputFields: [
      { name: 'token', placeholder: 'grn_...', type: 'password' },
    ],
  },
  {
    connector_id: 'imessage',
    display_name: 'iMessage',
    auth_type: 'local',
    category: 'communication',
    icon: 'MessageSquare',
    color: 'text-green-400',
    description: c.imessage.descricao,
    unitLabel: c.imessage.unidade,
    steps: [
      {
        label: c.imessage.passo1,
      },
      {
        label: c.imessage.passo2,
      },
      {
        label: c.imessage.passo3,
      },
    ],
  },
  // ── Documents ──────────────────────────────────────────────────────
  {
    connector_id: 'obsidian',
    display_name: 'Obsidian',
    auth_type: 'filesystem',
    category: 'documents',
    icon: 'FolderOpen',
    color: 'text-purple-300',
    description: c.obsidian.descricao,
    unitLabel: c.obsidian.unidade,
    steps: [
      {
        label: c.obsidian.passo1,
      },
      {
        label: c.obsidian.passo2,
      },
      {
        label: c.obsidian.passo3,
      },
    ],
    inputFields: [
      { name: 'path', placeholder: '/Users/you/Documents/MyVault', type: 'text' },
    ],
  },
  {
    connector_id: 'gdrive',
    display_name: 'Google Drive',
    auth_type: 'oauth',
    category: 'documents',
    icon: 'FolderOpen',
    color: 'text-blue-400',
    description: c.gdrive.descricao,
    unitLabel: c.gdrive.unidade,
    steps: [
      {
        label: c.gdrive.passo1,
        url: 'https://console.cloud.google.com/projectcreate',
        urlLabel: c.gdrive.linkPasso1,
      },
      {
        label: c.gdrive.passo2,
        url: 'https://console.cloud.google.com/apis/library/drive.googleapis.com',
        urlLabel: c.gdrive.linkPasso2,
      },
      {
        label: c.gdrive.passo3,
        url: 'https://console.cloud.google.com/apis/credentials',
        urlLabel: c.gdrive.linkPasso3,
      },
      {
        label: c.gdrive.passo4,
      },
    ],
    inputFields: [
      { name: 'email', placeholder: c.gdrive.idCliente, type: 'text' },
      { name: 'password', placeholder: 'Client Secret', type: 'password' },
    ],
  },
  // ── PIM (Calendar, Contacts) ───────────────────────────────────────
  {
    connector_id: 'gcalendar',
    display_name: 'Google Calendar',
    auth_type: 'oauth',
    category: 'pim',
    icon: 'Calendar',
    color: 'text-blue-400',
    description: c.gcalendar.descricao,
    unitLabel: c.gcalendar.unidade,
    steps: [
      {
        label: c.gcalendar.passo1,
        url: 'https://console.cloud.google.com/projectcreate',
        urlLabel: c.gcalendar.linkPasso1,
      },
      {
        label: c.gcalendar.passo2,
        url: 'https://console.cloud.google.com/apis/library/calendar-json.googleapis.com',
        urlLabel: c.gcalendar.linkPasso2,
      },
      {
        label: c.gcalendar.passo3,
        url: 'https://console.cloud.google.com/apis/credentials',
        urlLabel: c.gcalendar.linkPasso3,
      },
      {
        label: c.gcalendar.passo4,
      },
    ],
    inputFields: [
      { name: 'email', placeholder: 'Client ID', type: 'text' },
      { name: 'password', placeholder: 'Client Secret', type: 'password' },
    ],
  },
  {
    connector_id: 'gcontacts',
    display_name: 'Google Contacts',
    auth_type: 'oauth',
    category: 'pim',
    icon: 'Users',
    color: 'text-blue-400',
    description: c.gcontacts.descricao,
    unitLabel: c.gcontacts.unidade,
    steps: [
      {
        label: c.gcontacts.passo1,
        url: 'https://console.cloud.google.com/projectcreate',
        urlLabel: c.gcontacts.linkPasso1,
      },
      {
        label: c.gcontacts.passo2,
        url: 'https://console.cloud.google.com/apis/library/people.googleapis.com',
        urlLabel: c.gcontacts.linkPasso2,
      },
      {
        label: c.gcontacts.passo3,
        url: 'https://console.cloud.google.com/apis/credentials',
        urlLabel: c.gcontacts.linkPasso3,
      },
      {
        label: c.gcontacts.passo4,
      },
    ],
    inputFields: [
      { name: 'email', placeholder: 'Client ID', type: 'text' },
      { name: 'password', placeholder: 'Client Secret', type: 'password' },
    ],
  },
  {
    connector_id: 'apple_notes',
    display_name: 'Apple Notes',
    auth_type: 'local',
    category: 'documents',
    icon: 'FileText',
    color: 'text-yellow-400',
    description: c.appleNotes.descricao,
    unitLabel: c.appleNotes.unidade,
    steps: [
      {
        label: c.appleNotes.passo1,
      },
      {
        label: c.appleNotes.passo2,
      },
      {
        label: c.appleNotes.passo3,
      },
    ],
  },
  {
    connector_id: 'apple_contacts',
    display_name: 'Apple Contacts',
    auth_type: 'local',
    category: 'pim',
    icon: 'Users',
    color: 'text-orange-400',
    description: c.appleContacts.descricao,
    unitLabel: c.appleContacts.unidade,
    steps: [
      {
        label: c.appleContacts.passo1,
      },
      {
        label: c.appleContacts.passo2,
      },
      {
        label: c.appleContacts.passo3,
      },
    ],
  },
  {
    connector_id: 'outlook',
    display_name: 'Outlook',
    auth_type: 'oauth',
    category: 'communication',
    icon: 'Mail',
    color: 'text-blue-400',
    description: c.outlook.descricao,
    unitLabel: c.outlook.unidade,
    steps: [
      {
        label: c.outlook.passo1,
        url: 'https://portal.azure.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade',
        urlLabel: c.outlook.linkPasso1,
      },
      {
        label: c.outlook.passo2,
      },
      {
        label: c.outlook.passo3,
      },
      {
        label: c.outlook.passo4,
      },
    ],
    inputFields: [
      { name: 'email', placeholder: 'Application (client) ID', type: 'text' },
      { name: 'password', placeholder: 'Client Secret Value', type: 'password' },
    ],
  },
  {
    connector_id: 'dropbox',
    display_name: 'Dropbox',
    auth_type: 'oauth',
    category: 'documents',
    icon: 'FolderOpen',
    color: 'text-blue-300',
    description: c.dropbox.descricao,
    unitLabel: c.dropbox.unidade,
    steps: [
      {
        label: c.dropbox.passo1,
        url: 'https://www.dropbox.com/developers/apps/create',
        urlLabel: c.dropbox.linkPasso1,
      },
      {
        label: c.dropbox.passo2,
      },
      {
        label: c.dropbox.passo3,
      },
    ],
    inputFields: [
      { name: 'token', placeholder: 'Access token (sl.u...)', type: 'password' },
    ],
  },
  {
    connector_id: 'whatsapp',
    display_name: 'WhatsApp',
    auth_type: 'oauth',
    category: 'communication',
    icon: 'MessageSquare',
    color: 'text-green-400',
    description: c.whatsapp.descricao,
    unitLabel: c.whatsapp.unidade,
    steps: [
      {
        label: c.whatsapp.passo1,
        url: 'https://developers.facebook.com/apps/',
        urlLabel: c.whatsapp.linkPasso1,
      },
      {
        label: c.whatsapp.passo2,
      },
      {
        label: c.whatsapp.passo3,
      },
    ],
    inputFields: [
      { name: 'token', placeholder: 'Phone Number ID:Access Token', type: 'password' },
    ],
  },
];
