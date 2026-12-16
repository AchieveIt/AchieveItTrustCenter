Feature: Triage private Trust Center access requests by requester email domain
  As an AchieveIt Trust Center maintainer
  I want access requests from ineligible email domains rejected automatically
  So that only agency, military, AchieveIt and SunStone requesters reach manual review

  Scenario Outline: Requester email domains are triaged
    Given an access request issue with requester email "<email>"
    When the access request is triaged
    Then the issue is recognised as an access request
    And the request is <decision>

    Examples:
      | email                   | decision |
      | analyst@va.gov          | allowed  |
      | officer@us.af.mil       | allowed  |
      | security@achieveit.com  | allowed  |
      | advisor@sunstonesecure.com | allowed |
      | someone@gmail.com       | rejected |
      | x@achieveit.com.evil.io | rejected |

  Scenario: Issues that are not access requests are ignored
    Given an issue that does not use the access request form
    When the access request is triaged
    Then the issue is not recognised as an access request

