Feature: Build the FedRAMP certification package overview JSON
  As an AchieveIt Trust Center maintainer
  I want the published JSON generated from the source-of-truth block in README.md
  So that the README and the public FedRAMP JSON never drift apart

  Scenario: The repository README produces the package overview JSON
    When the package overview is built from the repository README
    Then the build succeeds
    And the JSON names package "FR2106555313" from provider "AchieveIt Online, LLC"
    And the JSON declares the FedRAMP certification package overview schema

  Scenario: A README without the source-of-truth block fails the build
    Given a README without the source-of-truth markers
    When the package overview is built from that README
    Then the build fails with a message about missing markers
