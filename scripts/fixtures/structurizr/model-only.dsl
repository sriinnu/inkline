workspace {
    model {
        user = person "User"
        app = softwareSystem "App"
        user -> app "Uses"
    }
}
