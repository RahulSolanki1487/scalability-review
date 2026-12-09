// Dummy Azure Bicep for scalability-review tests. See tests/dummies/README.md for the PLANTED marker format.
param location string = resourceGroup().location

// PLANTED:IAC-SINGLE the App Service plan is one small fixed instance: no redundancy and no headroom for a spike
resource plan 'Microsoft.Web/serverfarms@2023-01-01' = {
  name: 'plan-app'
  location: location
  sku: { name: 'B1', capacity: 1 }
}

// PLANTED:IAC-AUTOSCALE no Microsoft.Insights/autoscalesettings resource exists, so a traffic spike cannot add instances
resource site 'Microsoft.Web/sites@2023-01-01' = {
  name: 'app-orders'
  location: location
  properties: {
    serverFarmId: plan.id
    // PLANTED:IAC-HEALTH no healthCheckPath and alwaysOn is off, so cold starts and dead instances stay in rotation
    siteConfig: { alwaysOn: false }
  }
}

resource sql 'Microsoft.Sql/servers@2023-05-01-preview' = {
  name: 'sql-orders'
  location: location
  properties: { administratorLogin: 'app', administratorLoginPassword: 'change-me' }
}

// PLANTED:IAC-DBTIER PLANTED:IAC-DBHA the database is on the lowest tier with no zone redundancy or read scale-out
resource db 'Microsoft.Sql/servers/databases@2023-05-01-preview' = {
  parent: sql
  name: 'orders'
  location: location
  sku: { name: 'Basic', tier: 'Basic' }
}

resource storage 'Microsoft.Storage/storageAccounts@2023-01-01' = {
  name: 'storders'
  location: location
  sku: { name: 'Standard_LRS' }
  kind: 'StorageV2'
  properties: {
    // PLANTED:IAC-PUBLIC uploads are publicly readable: allowBlobPublicAccess is on
    allowBlobPublicAccess: true
  }
}

// PLANTED:IAC-MONITOR no Application Insights or alert resource exists, so nobody is told when latency or errors rise
