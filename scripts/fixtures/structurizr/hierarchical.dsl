workspace {
    !identifiers hierarchical

    model {
        u = person "User"
        shop = softwareSystem "Shop" {
            web = container "Web" "" "React"
            api = container "API" "" "Go"
            db = container "Orders DB" "" "PostgreSQL"
            queue = container "Events" "" "Kafka"
            web -> api "Calls" "HTTPS"
            api -> db "Reads and writes"
            api -> queue "Publishes order events"
        }
        billing = softwareSystem "Billing" {
            api = container "Billing API" "" "Kotlin"
        }
        u -> shop.web "Shops with"
        shop.queue -> billing.api "Feeds"
    }

    views {
        container shop {
            include *
            autoLayout lr
        }
        container billing "BillingContainers" {
            include *
        }
    }
}
