param location string = resourceGroup().location

resource plan 'Microsoft.Web/serverfarms@2023-01-01' = {
  name: 'plan-app'
  location: location
  sku: { name: 'P1v3', capacity: 2 }
  properties: { zoneRedundant: true }
}

resource site 'Microsoft.Web/sites@2023-01-01' = {
  name: 'app-orders'
  location: location
  properties: {
    serverFarmId: plan.id
    siteConfig: { alwaysOn: true, healthCheckPath: '/health' }
  }
}

resource autoscale 'Microsoft.Insights/autoscalesettings@2022-10-01' = {
  name: 'autoscale-app'
  location: location
  properties: {
    targetResourceUri: plan.id
    profiles: [
      {
        name: 'default'
        capacity: { minimum: '2', maximum: '10', default: '2' }
        rules: [
          {
            metricTrigger: { metricName: 'CpuPercentage', metricResourceUri: plan.id, operator: 'GreaterThan', threshold: 65, statistic: 'Average', timeAggregation: 'Average', timeWindow: 'PT5M', timeGrain: 'PT1M' }
            scaleAction: { direction: 'Increase', type: 'ChangeCount', value: '1', cooldown: 'PT5M' }
          }
        ]
      }
    ]
  }
}

resource sql 'Microsoft.Sql/servers@2023-05-01-preview' = {
  name: 'sql-orders'
  location: location
  properties: { administratorLogin: 'app', administratorLoginPassword: 'from-key-vault' }
}

resource db 'Microsoft.Sql/servers/databases@2023-05-01-preview' = {
  parent: sql
  name: 'orders'
  location: location
  sku: { name: 'GP_Gen5_2', tier: 'GeneralPurpose' }
  properties: { zoneRedundant: true }
}

resource storage 'Microsoft.Storage/storageAccounts@2023-01-01' = {
  name: 'storders'
  location: location
  sku: { name: 'Standard_ZRS' }
  kind: 'StorageV2'
  properties: { allowBlobPublicAccess: false }
}

resource insights 'Microsoft.Insights/components@2020-02-02' = {
  name: 'ai-orders'
  location: location
  kind: 'web'
  properties: { Application_Type: 'web' }
}
