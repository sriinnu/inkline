/*
 * Internet banking system, modelled after the Structurizr "Big Bank plc" sample.
 */
workspace "Big Bank plc" "Internet banking system" {

    !identifiers flat
    !docs docs
    !adrs decisions

    model {
        customer = person "Personal Banking Customer" "A customer of the bank, with personal bank accounts."

        group "Big Bank plc" {
            supportStaff = person "Customer Service Staff" "Customer service staff within the bank." "Bank Staff"
            mainframe = softwareSystem "Mainframe Banking System" "Stores core banking information." "Existing System"

            internetBanking = softwareSystem "Internet Banking System" "Lets customers view their accounts and make payments." {
                webApp = container "Web Application" "Delivers the static content and the SPA." "Java and Spring MVC"
                spa = container "Single-Page Application" "Banking functionality in the browser." "JavaScript and Angular" "Web Browser"
                api = container "API Application" "Banking functionality via a JSON/HTTPS API." "Java and Spring MVC" {
                    signin = component "Sign In Controller" "Allows users to sign in." "Spring MVC Rest Controller"
                    accounts = component "Accounts Summary Controller" "Account summaries." "Spring MVC Rest Controller"
                    security = component "Security Component" "Sign in and password changes." "Spring Bean"
                    facade = component "Mainframe Banking System Facade" "A facade onto the mainframe." "Spring Bean"
                }
                database = container "Database" "Stores user registration and credentials." "Oracle Database Schema" "Database"
            }
        }

        email = softwareSystem "E-mail System" "The internal Microsoft Exchange e-mail system." "External"

        # Relationships between people and software systems
        customer -> internetBanking "Views account balances, and makes payments using"
        internetBanking -> mainframe "Gets account information from, and makes payments using"
        internetBanking -> email "Sends e-mail using"
        email -> customer "Sends e-mails to"
        customer -> supportStaff "Asks questions to" "Telephone"

        // Relationships to and between containers
        customer -> webApp "Visits bigbank.com using" "HTTPS"
        customer -> spa "Views account balances, and makes payments using"
        webApp -> spa "Delivers to the customer's web browser"
        spa -> signin "Makes API calls to" "JSON/HTTPS"
        spa -> accounts "Makes API calls to" "JSON/HTTPS"
        signin -> security "Uses"
        accounts -> facade "Uses"
        security -> database "Reads from and writes to" "SQL/TCP"
        facade -> mainframe "Makes API calls to" "XML/HTTPS"
        api -> email "Sends e-mail using"

        live = deploymentEnvironment "Live" {
            deploymentNode "Customer's computer" "" "Microsoft Windows or Apple macOS" {
                deploymentNode "Web Browser" "" "Chrome, Firefox, Safari, or Edge" {
                    liveSpa = containerInstance spa
                }
            }
            deploymentNode "Big Bank plc" "" "Big Bank plc data center" {
                deploymentNode "bigbank-web***" "" "Ubuntu 16.04 LTS" "" 4 {
                    deploymentNode "Apache Tomcat" "" "Apache Tomcat 8.x" {
                        liveWeb = containerInstance webApp
                    }
                }
                deploymentNode "bigbank-api***" "" "Ubuntu 16.04 LTS" "" 8 {
                    deploymentNode "Apache Tomcat" "" "Apache Tomcat 8.x" {
                        liveApi = containerInstance api
                    }
                }
                deploymentNode "bigbank-db01" "" "Ubuntu 16.04 LTS" {
                    deploymentNode "Oracle - Primary" "" "Oracle 12c" {
                        liveDb = containerInstance database
                    }
                }
                lb = infrastructureNode "Load balancer" "Routes traffic." "F5"
            }
        }
        lb -> liveWeb "Forwards requests to" "HTTPS"
    }

    views {
        systemlandscape "SystemLandscape" {
            include *
            autoLayout
        }

        systemcontext internetBanking "SystemContext" "Context of the internet banking system" {
            include *
            animation {
                internetBanking
                customer
            }
            autoLayout lr
        }

        container internetBanking "Containers" {
            include *
            autoLayout
        }

        component api "Components" {
            include *
            autoLayout
        }

        dynamic api "SignIn" "Summarises how the sign in feature works." {
            spa -> signin "Submits credentials to"
            signin -> security "Validates credentials using"
            security -> database "select * from users where username = ?"
            database -> security "Returns user data to"
            security -> signin "Returns true if the hashed password matches"
            signin -> spa "Sends back an authentication token to"
            autoLayout
        }

        deployment internetBanking "Live" "LiveDeployment" {
            include *
            autoLayout
        }

        filtered "SystemLandscape" include "Bank Staff" "Filtered"

        styles {
            element "Person" {
                shape person
                background #08427b
            }
            element "Database" {
                shape cylinder
            }
        }
        theme default
    }
}
